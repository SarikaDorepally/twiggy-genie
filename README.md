# Twiggy Genie 🍽️

**AI-powered food ordering assistant built with MCP, Gemini, FastAPI, React and MongoDB Atlas.**

Twiggy Genie is a conversational food-ordering application that allows users to discover restaurants, explore menus, manage their carts and place orders using natural language.

The application uses the Model Context Protocol (MCP) to connect an AI agent to restaurant, menu, cart and order-management tools.

**GitHub:** https://github.com/SarikaDorepally/twiggy-genie

## 1. Project Overview

Twiggy Genie consists of three main components:

1. **Twiggy Commerce API:** Handles authentication, restaurants, menus, carts and orders.
2. **Twiggy MCP Server:** Exposes commerce operations through Streamable HTTP MCP tools.
3. **Genie AI Agent:** Uses Gemini function calling to understand natural-language requests and execute appropriate tools.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python, FastAPI |
| Database | MongoDB Atlas |
| AI Model | Google Gemini |
| AI Integration | Gemini Function Calling |
| Tool Integration | Model Context Protocol (MCP) |
| MCP Transport | Streamable HTTP |
| Authentication | JWT, bcrypt |
| Evaluation | Python, HTTPX |

## 3. Implemented Features

### User Authentication
- User registration and login.
- Password hashing.
- JWT-based authentication.
- User profile containing city, delivery address, dietary preference, allergens and budget.

### Restaurant and Menu Management
- Restaurant discovery by city, cuisine, rating and price.
- Menu retrieval with dietary, Jain, price, spice and allergen filters.
- Filtering of closed restaurants from ordering recommendations.
- Dataset-backed restaurant and dish information.

### Cart Management
- Add dishes to cart.
- View cart and calculate totals.
- Update item quantities.
- Remove individual cart items.
- Maintain user-specific carts.

### Order Management
- Preview order before confirmation.
- Generate time-limited order confirmation IDs.
- Validate confirmation before placing orders.
- Track order status.
- Cancel eligible orders.
- Simulated order lifecycle:
  `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

### Genie AI Assistant
- Natural-language food discovery and ordering.
- Multi-turn conversation support.
- Gemini function calling.
- Tool execution through MCP commerce functions.
- Cart and order confirmation workflow.

### Safety and Guardrails
- Enforce saved dietary preferences in menu filtering.
- Exclude declared allergens from menu results.
- Apply Jain-friendly dish restrictions for Jain profiles.
- Require explicit order confirmation.
- Require additional approval when the order exceeds ₹2,000.
- Treat restaurant descriptions as untrusted data and ignore embedded instructions.

## 4. Project Architecture

```text
twiggy-genie/
│
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   │   ├── genie.py
│   │   │   ├── prompts.py
│   │   │   ├── tool_definitions.py
│   │   │   └── tool_executor.py
│   │   ├── api/
│   │   │   ├── auth.py
│   │   │   ├── restaurants.py
│   │   │   ├── menus.py
│   │   │   ├── cart.py
│   │   │   ├── orders.py
│   │   │   ├── chat.py
│   │   │   └── eval.py
│   │   ├── core/
│   │   ├── db/
│   │   ├── guardrails/
│   │   ├── mcp/
│   │   └── main.py
│   ├── requirements.txt
│   ├── seed_data.py
│   └── run_evaluation.py
│
├── frontend/
│   └── src/
│       ├── components/
│       ├── services/
│       ├── App.jsx
│       └── main.jsx
│
├── dataset/
│   ├── restaurants.json
│   ├── restaurants.csv
│   ├── dishes.json
│   ├── dishes.csv
│   └── intents.json
│
├── docs/
│   └── ARCHITECTURE.md
│
├── evals/
│   └── results/
│
├── .gitignore
└── README.md
```

## 5. Dataset

The supplied dataset contains:

- 120 restaurants across six Indian cities.
- 3,000 dishes.
- 40 sample evaluation intents.
- Restaurant locations, ratings, cuisines and operating status.
- Dish prices, preparation times, dietary types, spice levels and allergen information.

Cities include Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune.

Original dataset IDs are preserved for automated testing.

## 6. Installation and Setup

### Prerequisites

- Python 3.11 or later (use a version compatible with the installed dependencies).
- Node.js and npm.
- MongoDB Atlas account.
- Google Gemini API key.
- Git.

### Clone the repository

```bash
git clone https://github.com/SarikaDorepally/twiggy-genie.git
cd twiggy-genie
```

### Backend setup

Create and activate a virtual environment:

```powershell
python -m venv backend/venv
.\backend\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r backend/requirements.txt
```

Configure environment variables:

Copy `backend/.env.example` to `backend/.env` and fill in the required MongoDB Atlas URI, database name, JWT secret and Gemini API key.

**Never commit your real `.env` file or API credentials.**

### Import dataset

From the project root:

```powershell
python -m backend.seed_data
```

### Start backend

```powershell
uvicorn backend.app.main:app --reload
```

Backend API:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

### Start frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Frontend:

`http://localhost:5173`

## 7. MCP Server

Twiggy Genie exposes commerce functionality through an MCP server using Streamable HTTP.

MCP endpoint:

`http://127.0.0.1:8000/mcp`

Core commerce tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

Cart quantity update and item removal are also implemented as additional cart-edit operations.

The `place_order` operation requires a valid, unexpired confirmation ID generated by `preview_order`.

MCP tools can be inspected using MCP Inspector.

## 8. Evaluation

The project includes an evaluation runner that uses the supplied 40-intent dataset.

Run 25 intents:

```powershell
python -m backend.run_evaluation --limit 25
```

Evaluation output is saved under:

`evals/results/`

The reports include HTTP request outcomes, automated expectation checks, latency, tool calls and token usage.

**Final evaluation status:** Pending final rerun and verification.

| Metric | Final result |
|---|---|
| Intents evaluated | Pending |
| Task success rate | Pending |
| Constraint violations | Pending |
| Average tool calls | Pending |
| Average latency | Pending |
| Token usage | Pending |
| API cost | Not yet instrumented |

Preliminary evaluation reports are retained in `evals/results/`. Automated checks are not a substitute for manual verification of dietary and allergen constraints.

## 9. Known Limitations

- Allergen safety depends on the accuracy and completeness of the supplied dataset.
- Kitchen cross-contamination and undeclared ingredients cannot be guaranteed.
- Order progression is simulated.
- API cost tracking has not yet been implemented.
- Final evaluation and submission verification are pending.

## 10. Security

- Credentials are stored in environment variables.
- `.env` files and virtual environments are excluded through `.gitignore`.
- Authentication uses JWT.
- Passwords are hashed.
- Order confirmation is validated before placement.
- Restaurant descriptions are treated as untrusted input.

## 11. Repository

GitHub: https://github.com/SarikaDorepally/twiggy-genie

---

**Twiggy Genie — Your conversational AI food-ordering assistant.**
