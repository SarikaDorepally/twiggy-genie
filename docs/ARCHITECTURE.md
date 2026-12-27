# Twiggy Genie Architecture

## Planned components
1. React Genie web application.
2. FastAPI commerce backend.
3. Remote MCP server at `/mcp` with bearer-token authentication.
4. Genie agent using the same commerce services and MCP tool contracts.
5. MongoDB collections for users, restaurants, dishes, carts, orders,
   confirmations, conversations and group-order sessions.
6. Evaluation runner using the supplied 40 intents.

## Security boundaries
- Every cart/order query is scoped to the authenticated user.
- Diet and allergen constraints are validated by backend code.
- Restaurant descriptions are untrusted data, never instructions.
- `place_order` requires a valid, unexpired, user-owned confirmation created
  by `preview_order`.
- Closed restaurants cannot accept orders.
