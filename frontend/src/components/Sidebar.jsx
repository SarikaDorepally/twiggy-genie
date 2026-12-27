
import {
  Leaf,
  MessageSquare,
  ShoppingBag,
  Clock,
  Settings,
  Plus,
} from "lucide-react";

function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <Leaf size={23} />
        </div>
        <h2>
          Twiggy<span>Genie</span>
        </h2>
      </div>

      <button className="new-chat">
        <Plus size={18} /> New Chat
      </button>

      <p className="menu-heading">MENU</p>

      <nav className="sidebar-menu">
        <a className="active">
          <MessageSquare size={19} /> AI Assistant
        </a>
        <a>
          <ShoppingBag size={19} /> My Orders
        </a>
        <a>
          <Clock size={19} /> Order History
        </a>
      </nav>

      <div className="sidebar-bottom">
        <a>
          <Settings size={19} /> Settings
        </a>

        <div className="profile">
          <div className="avatar">S</div>
          <div>
            <strong>Welcome!</strong>
            <small>Food lover</small>
          </div>
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
