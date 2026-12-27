# Twiggy Genie

AI-powered food ordering over MCP. This repository is the clean project scaffold.

## Stack
- Frontend: React + Vite + CSS
- Backend: Python + FastAPI
- Database: MongoDB Atlas
- MCP: Official Python MCP SDK, Streamable HTTP
- Agent: Gemini tool calling
- Evaluation: Python + pytest

## Initial setup
1. Create a Python virtual environment.
2. Install backend dependencies:
   `pip install -r backend/requirements.txt`
3. Copy `backend/.env.example` to `backend/.env`.
4. Fill in your MongoDB Atlas URI, database username/password, JWT secret and Gemini key.
5. From the repository root, run:
   `python -m backend.test_db`
6. Start the API:
   `uvicorn backend.app.main:app --reload`

API docs: http://127.0.0.1:8000/docs

## Dataset
The original supplied dataset files are in `dataset/`. Preserve all source IDs.
Do not commit credentials or real `.env` files.

## Project status
Fresh scaffold. Dataset import, auth, commerce services, MCP tools, agent, UI,
guardrails, evaluation and deployment are to be implemented and tested in phases.
