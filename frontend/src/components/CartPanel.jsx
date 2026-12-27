
import { ShoppingCart, ShoppingBag } from "lucide-react";

function CartPanel({ cartItems }) {
  return (
    <aside className="cart-panel">
      <div className="cart-heading">
        <div>
          <h2>Your Cart</h2>
          <p>Review your selected food</p>
        </div>
        <ShoppingCart size={22} />
      </div>

      {cartItems.length === 0 ? (
        <div className="empty-cart">
          <div className="empty-cart-icon">
            <ShoppingBag size={30} />
          </div>
          <h3>Your cart is empty</h3>
          <p>Ask Genie to find something delicious!</p>
        </div>
      ) : (
        <div className="cart-items">
          {cartItems.map((item) => (
            <div key={item.id}>{item.name} × {item.quantity}</div>
          ))}
        </div>
      )}

      <div className="cart-footer">
        <p>Subtotal <strong>₹0</strong></p>
        <p>Delivery fee <strong>₹0</strong></p>
        <div className="cart-total">
          <span>Total</span>
          <strong>₹0</strong>
        </div>

        <button className="checkout-button" disabled>
          Checkout
        </button>
        <small>Order confirmation required</small>
      </div>
    </aside>
  );
}

export default CartPanel;
