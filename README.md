# Project Management MVP

## Local run (Docker)

- Mac: scripts/start-mac.sh
- Linux: scripts/start-linux.sh
- Windows: scripts/start-windows.ps1

The app will be available at http://localhost:8000 (sign in with user / password).

The AI chat needs `OPENROUTER_API_KEY=...` in a `.env` file in the project root; the start script passes it to the container. Board data is kept in the `pm-data` Docker volume, so it survives stopping the container (`docker volume rm pm-data` deletes it).

## Stop container

- Mac: scripts/stop-mac.sh
- Linux: scripts/stop-linux.sh
- Windows: scripts/stop-windows.ps1

## Backend tests

From backend/:

    uv run pytest
    PM_BASE_URL=http://127.0.0.1:8000 uv run pytest   # includes integration tests
