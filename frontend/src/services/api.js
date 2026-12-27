
const API_BASE_URL = "http://127.0.0.1:8000";

export async function sendChatMessage(message, token, conversationHistory = []) {
  const response = await fetch(`${API_BASE_URL}/chat/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      message,
      conversation_history: conversationHistory,
    }),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "Unable to connect to Twiggy Genie");
  }

  return data;
}
