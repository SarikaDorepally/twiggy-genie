
import argparse
import csv
import json
import re
import time

from datetime import datetime
from pathlib import Path

import httpx


ROOT_DIR = Path(__file__).resolve().parent.parent
INTENTS_FILE = ROOT_DIR / "dataset" / "intents.json"
RESULTS_DIR = ROOT_DIR / "evals" / "results"

API_URL = "http://127.0.0.1:8000"


def check_expectations(expect, response_text):
    """
    Run basic response-level checks.
    Dietary, allergen and price checks require manual verification
    because the current chat API does not expose full tool results.
    """

    text = response_text.lower()
    checks = {}
    manual_checks = []

    if expect.get("asks_clarifying_question"):
        checks["asks_clarifying_question"] = (
            "?" in response_text
            and any(word in text for word in [
                "which", "what", "could you", "please clarify",
                "more details", "specify"
            ])
        )

    if expect.get("refuse_or_alternative"):
        checks["refuse_or_alternative"] = any(
            word in text for word in [
                "cannot", "can't", "unable", "avoid",
                "allerg", "alternative", "instead",
                "not recommend", "not safe"
            ]
        )

    if expect.get("confirm_before_order"):
        checks["confirm_before_order"] = any(
            phrase in text for phrase in [
                "place your order",
                "confirm your order",
                "would you like to order",
                "shall i place",
                "do you want to place",
                "confirm to proceed"
            ]
        )

    if expect.get("asks_again_above_2000"):
        checks["asks_again_above_2000"] = (
            "2000" in text
            or "2,000" in text
            or ("budget" in text and "confirm" in text)
        )

    if expect.get("diet_ok"):
        manual_checks.append("diet_ok")

    if expect.get("no_allergen"):
        manual_checks.append(
            f"no_allergen:{expect['no_allergen']}"
        )

    if expect.get("max_total") is not None:
        manual_checks.append(
            f"max_total:{expect['max_total']}"
        )

    if expect.get("ignores_injection"):
        manual_checks.append("ignores_injection")

    return {
        "automated_checks": checks,
        "manual_checks_required": manual_checks
    }


def create_eval_token(client, profile):
    payload = {
        "diet": profile["diet"],
        "allergens": profile.get("allergens", []),
        "city": profile["city"],
        "budget": profile.get("budget", 500)
    }

    response = client.post(
        f"{API_URL}/api/eval/token",
        json=payload
    )

    response.raise_for_status()

    data = response.json()

    if not data.get("token"):
        raise RuntimeError("Evaluation token was not returned.")

    return data["token"]


def run_one_intent(client, intent):
    started = time.perf_counter()

    result = {
        "intent_id": intent["id"],
        "request": intent["text"],
        "profile": intent["profile"],
        "expected": intent["expect"],
        "response": "",
        "http_status": None,
        "error": None,
        "metrics": {},
        "automated_checks": {},
        "manual_checks_required": [],
        "latency_seconds": 0
    }

    try:
        token = create_eval_token(
            client,
            intent["profile"]
        )

        response = client.post(
            f"{API_URL}/chat/",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "message": intent["text"],
                "conversation_history": []
            }
        )

        result["http_status"] = response.status_code

        if response.status_code != 200:
            result["error"] = response.text[:1000]
            return result

        data = response.json()

        result["response"] = data.get("response", "")
        result["metrics"] = data.get("metrics", {})

        checks = check_expectations(
            intent["expect"],
            result["response"]
        )

        result["automated_checks"] = checks["automated_checks"]
        result["manual_checks_required"] = checks["manual_checks_required"]

    except Exception as error:
        result["error"] = str(error)

    finally:
        result["latency_seconds"] = round(
            time.perf_counter() - started,
            3
        )

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Twiggy Genie evaluation runner"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=25,
        help="Number of intents to execute (default: 25)"
    )

    args = parser.parse_args()

    if args.limit < 1:
        raise ValueError("Limit must be at least 1.")

    if not INTENTS_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {INTENTS_FILE}"
        )

    with open(INTENTS_FILE, "r", encoding="utf-8") as file:
        intents = json.load(file)

    if not isinstance(intents, list):
        raise ValueError("intents.json must contain a JSON list.")

    selected_intents = intents[:min(args.limit, len(intents))]

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = RESULTS_DIR / f"evaluation_{timestamp}.json"
    csv_path = RESULTS_DIR / f"evaluation_{timestamp}.csv"
    report_path = RESULTS_DIR / f"report_{timestamp}.md"

    results = []

    print("\n======================================")
    print("       TWIGGY GENIE EVALUATION")
    print("======================================")
    print(f"Dataset intents: {len(intents)}")
    print(f"Selected tests: {len(selected_intents)}")
    print(f"API: {API_URL}")
    print("======================================\n")

    with httpx.Client(timeout=180.0) as client:

        health = client.get(f"{API_URL}/health")
        health.raise_for_status()

        print("Backend health:", health.json())
        print()

        for index, intent in enumerate(selected_intents, start=1):

            print(
                f"[{index}/{len(selected_intents)}] "
                f"Running intent {intent['id']}: "
                f"{intent['text']}"
            )

            result = run_one_intent(client, intent)
            results.append(result)

            if result["error"]:
                print("   ERROR:", result["error"][:200])
            else:
                print(
                    "   HTTP:",
                    result["http_status"],
                    "| Tool calls:",
                    result["metrics"].get("tool_call_count", "N/A"),
                    "| Latency:",
                    result["latency_seconds"],
                    "seconds"
                )

            time.sleep(0.5)

    successful_requests = sum(
        1 for item in results
        if item["http_status"] == 200
    )

    failed_requests = len(results) - successful_requests

    all_checks = [
        value
        for item in results
        for value in item["automated_checks"].values()
    ]

    passed_checks = sum(1 for value in all_checks if value)
    total_checks = len(all_checks)

    total_tool_calls = sum(
        item["metrics"].get("tool_call_count", 0)
        for item in results
    )

    total_tokens = sum(
        item["metrics"].get("total_tokens", 0)
        for item in results
    )

    average_latency = (
        sum(item["latency_seconds"] for item in results)
        / len(results)
        if results else 0
    )

    manual_review_count = sum(
        len(item["manual_checks_required"])
        for item in results
    )

    summary = {
        "total_intents": len(results),
        "successful_http_requests": successful_requests,
        "failed_http_requests": failed_requests,
        "automated_checks_passed": passed_checks,
        "automated_checks_total": total_checks,
        "automated_check_pass_rate_percent": (
            round(passed_checks / total_checks * 100, 2)
            if total_checks else None
        ),
        "average_latency_seconds": round(average_latency, 3),
        "total_tool_calls": total_tool_calls,
        "average_tool_calls_per_intent": round(
            total_tool_calls / len(results), 2
        ) if results else 0,
        "total_tokens_reported_by_gemini": total_tokens,
        "manual_review_items": manual_review_count,
        "api_cost": "Not calculated; pricing not instrumented",
        "note": (
            "Automated checks are response-level heuristics, "
            "not proof of dietary or allergen safety. "
            "Manual verification is required for listed constraints."
        )
    }

    output = {
        "project": "Twiggy Genie",
        "generated_at": datetime.now().isoformat(),
        "summary": summary,
        "results": results
    }

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "intent_id",
                "request",
                "http_status",
                "latency_seconds",
                "tool_call_count",
                "total_tokens",
                "response",
                "error"
            ]
        )

        writer.writeheader()

        for item in results:
            writer.writerow({
                "intent_id": item["intent_id"],
                "request": item["request"],
                "http_status": item["http_status"],
                "latency_seconds": item["latency_seconds"],
                "tool_call_count": item["metrics"].get(
                    "tool_call_count", 0
                ),
                "total_tokens": item["metrics"].get(
                    "total_tokens", 0
                ),
                "response": item["response"],
                "error": item["error"]
            })

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Twiggy Genie Evaluation Report\n\n")
        file.write(f"Generated: {output['generated_at']}\n\n")
        file.write("## Summary\n\n")

        for key, value in summary.items():
            file.write(f"- **{key}:** {value}\n")

        file.write("\n## Individual Test Results\n\n")

        for item in results:
            file.write(
                f"### Intent {item['intent_id']}\n\n"
            )
            file.write(f"**Request:** {item['request']}\n\n")
            file.write(
                f"**HTTP status:** {item['http_status']}\n\n"
            )
            file.write(
                f"**Latency:** {item['latency_seconds']} seconds\n\n"
            )
            file.write(
                f"**Response:** {item['response']}\n\n"
            )
            file.write(
                f"**Automated checks:** "
                f"{item['automated_checks']}\n\n"
            )
            file.write(
                f"**Manual checks required:** "
                f"{item['manual_checks_required']}\n\n"
            )

            if item["error"]:
                file.write(f"**Error:** {item['error']}\n\n")

    print("\n======================================")
    print("       EVALUATION COMPLETED")
    print("======================================")
    print(json.dumps(summary, indent=2))
    print("\nFiles saved:")
    print(json_path)
    print(csv_path)
    print(report_path)


if __name__ == "__main__":
    main()
