
import time
import re

from google import genai
from google.genai import types

from backend.app.core.config import settings
from backend.app.agent.prompts import SYSTEM_PROMPT
from backend.app.agent.tool_definitions import GEMINI_TOOLS
from backend.app.agent.tool_executor import execute_tool


# Validate Gemini API key
if not settings.gemini_api_key:
    raise ValueError("GEMINI_API_KEY is missing.")


# Initialize Gemini client
client = genai.Client(api_key=settings.gemini_api_key)


def generate_response(
    message: str,
    token: str,
    conversation_history=None,
    return_metadata=False
):
    """
    Generate a response using Gemini and execute available
    Twiggy Genie tools when required.

    Includes:
    - Conversation history support
    - MCP tool execution
    - Tool-call tracking
    - Token usage tracking
    - Execution time tracking
    - Retry handling for Gemini 429 rate-limit errors
    """

    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY is missing.")

    if not token:
        raise ValueError("Authentication token is required.")

    start_time = time.perf_counter()

    contents = []
    tool_calls = []

    total_input_tokens = 0
    total_output_tokens = 0
    total_tokens = 0

    # Add previous conversation messages
    for item in conversation_history or []:

        if item["role"] not in ["user", "model"]:
            continue

        contents.append(
            types.Content(
                role=item["role"],
                parts=[
                    types.Part.from_text(
                        text=item["content"]
                    )
                ]
            )
        )

    # Add current user message
    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=message)
            ]
        )
    )

    final_answer = ""

    # Maximum Gemini/tool-calling iterations
    for _ in range(8):

        response = None

        # Retry Gemini once if a rate limit is reached
        for attempt in range(2):

            try:
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=GEMINI_TOOLS,
                        temperature=0.2
                    )
                )

                break

            except Exception as error:

                error_message = str(error)

                is_rate_limit = (
                    "429" in error_message
                    or "RESOURCE_EXHAUSTED" in error_message
                )

                if is_rate_limit:

                    if attempt == 0:

                        # Extract retry delay from Gemini error
                        match = re.search(
                            r"retry in ([0-9.]+)s",
                            error_message,
                            re.IGNORECASE
                        )

                        wait_seconds = (
                            float(match.group(1)) + 1
                            if match
                            else 22
                        )

                        print(
                            f"Gemini rate limit reached. "
                            f"Retrying in {wait_seconds:.1f} seconds..."
                        )

                        time.sleep(wait_seconds)

                        continue

                    final_answer = (
                        "Gemini is temporarily busy because its API "
                        "request limit has been reached. "
                        "Please try again shortly."
                    )

                    break

                # Do not hide unrelated errors
                raise

        # Stop if Gemini could not return a response
        if response is None:
            break

        # Collect token usage
        usage = getattr(response, "usage_metadata", None)

        if usage:
            total_input_tokens += (
                getattr(usage, "prompt_token_count", 0) or 0
            )

            total_output_tokens += (
                getattr(usage, "candidates_token_count", 0) or 0
            )

            total_tokens += (
                getattr(usage, "total_token_count", 0) or 0
            )

        # Handle empty Gemini response
        if not response.candidates:
            final_answer = (
                "Sorry, I couldn't generate a response."
            )
            break

        model_content = response.candidates[0].content

        contents.append(model_content)

        # Extract function calls
        function_calls = [
            part.function_call
            for part in model_content.parts
            if part.function_call
        ]

        # No tool calls means Gemini has produced its final answer
        if not function_calls:
            final_answer = (
                response.text or "How else can I help you?"
            )
            break

        function_responses = []

        # Execute requested tools
        for function_call in function_calls:

            call_record = {
                "tool": function_call.name,
                "success": False,
                "error": None
            }

            try:

                arguments = dict(
                    function_call.args or {}
                )

                result = execute_tool(
                    function_name=function_call.name,
                    arguments=arguments,
                    token=token
                )

                call_record["success"] = True

                function_responses.append(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response={
                            "result": result
                        }
                    )
                )

            except Exception as error:

                call_record["error"] = str(error)

                function_responses.append(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response={
                            "error": str(error)
                        }
                    )
                )

            tool_calls.append(call_record)

        # Send tool results back to Gemini
        contents.append(
            types.Content(
                role="user",
                parts=function_responses
            )
        )

    else:

        final_answer = (
            "I couldn't complete that request within the "
            "tool-call limit. Please try again."
        )

    # Calculate execution time
    execution_time = round(
        time.perf_counter() - start_time,
        3
    )

    # Return normal response when metadata is not requested
    if not return_metadata:
        return final_answer

    # Return response and evaluation metrics
    return {
        "response": final_answer,
        "metrics": {
            "tool_call_count": len(tool_calls),
            "tool_calls": tool_calls,
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "total_tokens": total_tokens,
            "execution_time_seconds": execution_time
        }
    }
