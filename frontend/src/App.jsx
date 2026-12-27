
import { useState } from "react";
import { MessageCircle, ShoppingBag } from "lucide-react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import CartPanel from "./components/CartPanel";
import "./App.css";

function App() {
  const [token, setToken] = useState("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJkZTNjYWY2ZC0xNThhLTRiNjUtYTZkNi01MzUxNzNiYzMwNzUiLCJleHAiOjE3OTg0ODE1NTh9.JgXs1P_JL1_7uXKM2eh4qLmI8YcyOafPlz_onJ1xy_U");

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm Twiggy Genie 🍃 Your personal food assistant. What would you like to eat today?",
    },
  ]);

  const [cartItems, setCartItems] = useState([]);

  return (
    <div className="app-container">
      <Sidebar />

      <main className="main-content">
        <header className="topbar">
          <div>
            <h2>Genie Assistant</h2>
            <p>Your personal AI food companion</p>
          </div>

          <div className="online-status">
            <span></span> AI Assistant Online
          </div>
        </header>

        <ChatWindow
          messages={messages}
          setMessages={setMessages}
          token={token}
        />
      </main>

      <CartPanel cartItems={cartItems} />

      <div className="mobile-nav">
        <MessageCircle size={20} />
        <ShoppingBag size={20} />
      </div>
    </div>
  );
}

export default App;
