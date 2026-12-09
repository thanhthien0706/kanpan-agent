# Backend overview

## Stack

- Python 3.14, FastAPI, Uvicorn
- uv for dependencies (pyproject.toml, uv.lock)
- Pytest with httpx2

## Files

- app/main.py: FastAPI app and routes
- app/ai.py: OpenRouter client (`ask`, `ask_reply`), the Action and Reply models, model openai/gpt-oss-120b
- static/: frontend static export, created only in the Docker image; without it only the API is served
- tests/test_main.py: health and hello tests
- tests/test_chat.py: chat route, actions and OpenRouter client with the model mocked
- tests/test_board.py: board API tests on a temporary database
- tests/test_schema.py: checks the schema in docs/kanban-schema.json (see docs/DB_MODEL.md)
- tests/test_integration.py: tests against a running server; skipped unless PM_BASE_URL is set

## Routes

- GET /health: `{"status": "ok"}`
- GET /api/hello: `{"message": "hello"}`
- GET /api/board: the user's board (columns with cardIds, cards by id; ids are strings)
- PATCH /api/columns/{id}: rename only, body `{"title"}`; 204
- POST /api/cards: `{column_id, title, details?, position?}`; 201 `{"id"}`; no position appends
- PATCH /api/cards/{id}: any of `title, details, column_id, position`; 204; changing column without position appends
- DELETE /api/cards/{id}: 204
- POST /api/chat: `{message, history?, apply_updates?}` returns `{response, actions, model, board?}`. The model sees the board and answers with structured actions (create_card, update_card, move_card, delete_card) that are applied all or nothing; `board` is the updated board. 500 without OPENROUTER_API_KEY, 502 if OpenRouter fails or the model sends an invalid action or unknown id
- GET /: the frontend

Every /api/board, /api/columns and /api/cards request needs the `X-User` header (400 without). The user and an empty five-column board are created on first use. Ids of another user return 404, bad input 422. Positions are 0-based and kept contiguous.

## Database

- Schema is read from docs/kanban-schema.json (copied to /app/docs in the image) and created when the database is new
- File: backend/data/pm.db, or PM_DB_PATH; in Docker it is on the `pm-data` volume

## Commands (from backend/)

- uv run pytest
- uv run pytest --cov=app
- PM_BASE_URL=http://127.0.0.1:8000 uv run pytest
