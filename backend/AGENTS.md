# Backend overview

## Stack

- Python 3.14, FastAPI, Uvicorn
- uv for dependencies (pyproject.toml, uv.lock)
- Pytest with httpx2

## Files

- app/main.py: FastAPI app and routes
- static/: frontend static export, created only in the Docker image; without it only the API is served
- tests/test_main.py: unit tests
- tests/test_integration.py: tests against a running server; skipped unless PM_BASE_URL is set

## Routes

- GET /health: `{"status": "ok"}`
- GET /api/hello: `{"message": "hello"}`
- GET /: the frontend

## Commands (from backend/)

- uv run pytest
- uv run pytest --cov=app
- PM_BASE_URL=http://127.0.0.1:8000 uv run pytest
