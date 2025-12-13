# FinAssist AI Chat API (Mock)

Minimal FastAPI backend exposing `/api/chat` for the web UI. Currently mocked (no real LLM). Wire in your provider later.

## Run locally
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

## Docker
```bash
docker build -t finassist-api .
docker run -p 8000:8000 finassist-api
```

## Endpoint
- `POST /api/chat`
  - Body: `{ history: [], userMessage: string, currentState: string }`
  - Returns: `{ replyText, nextState, sideEffects, contextPatch }`

Replace the mock logic in `main.py` with a real LLM call when ready.

