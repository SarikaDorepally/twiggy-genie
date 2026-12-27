
from backend.app.agent.genie import generate_response

# Paste a fresh access_token obtained from your own
# successful /auth/login response. Do not share it.
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJkZTNjYWY2ZC0xNThhLTRiNjUtYTZkNi01MzUxNzNiYzMwNzUiLCJleHAiOjE3OTg0ODE1NTh9.JgXs1P_JL1_7uXKM2eh4qLmI8YcyOafPlz_onJ1xy_U"

history = []

print("\n========== TWIGGY GENIE CHAT ==========")
print("Type 'exit' to stop.\n")

while True:
    message = input("You: ").strip()

    if message.lower() in ["exit", "quit"]:
        print("Goodbye!")
        break

    if not message:
        continue

    try:
        response = generate_response(
            message=message,
            token=TOKEN,
            conversation_history=history
        )

        print("\nTwiggy Genie:", response, "\n")

        history.append({
            "role": "user",
            "content": message
        })

        history.append({
            "role": "model",
            "content": response
        })

    except Exception as error:
        print("\nError:", error)
