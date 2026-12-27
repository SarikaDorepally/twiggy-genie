
import { useState, useEffect, useRef } from "react";
import {
  Send,
  Sparkles,
  User,
  LoaderCircle,
  AlertCircle,
} from "lucide-react";

import { sendChatMessage } from "../services/api";

function ChatWindow({ messages, setMessages, token }) {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const messagesEndRef = useRef(null);

  // Automatically scroll to latest message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading]);

  const handleSend = async (text = input) => {
    const message = text.trim();

    if (!message || loading) return;

    if (!token) {
      setError("Please log in before chatting with Genie.");
      return;
    }

    const previousMessages = messages;

    const updatedMessages = [
      ...previousMessages,
      {
        role: "user",
        content: message,
      },
    ];

    setMessages(updatedMessages);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const history = previousMessages
        .filter((item) =>
          item.role === "user" || item.role === "assistant"
        )
        .map((item) => ({
          role: item.role === "assistant" ? "model" : "user",
          content: item.content,
        }));

      const data = await sendChatMessage(
        message,
        token,
        history
      );

      setMessages([
        ...updatedMessages,
        {
          role: "assistant",
          content: data.response,
        },
      ]);

    } catch (err) {
      setError(
        err.message || "Something went wrong. Please try again."
      );

    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="chat-section">

      <div className="welcome-card">
        <div className="sparkle-icon">
          <Sparkles size={25} />
        </div>

        <h1>What are you craving today?</h1>

        <p>
          Discover restaurants, explore menus and order food with AI.
        </p>

        <div className="suggestions">
          {[
            "Find vegetarian restaurants in Hyderabad",
            "Show me South Indian food",
            "Find food under ₹300",
          ].map((suggestion) => (
            <button
              key={suggestion}
              onClick={() => handleSend(suggestion)}
              disabled={loading}
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      <div className="messages">

        {messages.map((message, index) => (
          <div
            key={index}
            className={`message-row ${message.role}`}
          >
            <div className="message-avatar">
              {message.role === "user" ? (
                <User size={18} />
              ) : (
                <Sparkles size={18} />
              )}
            </div>

            <div className="message-bubble">
              {message.content}
            </div>
          </div>
        ))}

        {loading && (
          <div className="message-row assistant">
            <div className="message-avatar">
              <Sparkles size={18} />
            </div>

            <div className="message-bubble">
              <LoaderCircle
                className="loading-icon"
                size={18}
              />
              Genie is thinking...
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />

      </div>

      {error && (
        <div className="error-message">
          <AlertCircle size={16} />
          {error}
        </div>
      )}

      <div className="chat-input-area">

        <div className="chat-input">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Ask Genie anything about food..."
            disabled={loading}
          />

          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            aria-label="Send message"
          >
            {loading ? (
              <LoaderCircle size={19} />
            ) : (
              <Send size={19} />
            )}
          </button>
        </div>

        <p>
          Genie can make mistakes. Review your order before confirming.
        </p>

      </div>

    </section>
  );
}

export default ChatWindow;
