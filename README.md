# Project Management MVP

## Local run (Docker)

- Mac: scripts/start-mac.sh
- Linux: scripts/start-linux.sh
- Windows: scripts/start-windows.ps1

The backend will be available at http://localhost:8000

## Stop container

- Mac: scripts/stop-mac.sh
- Linux: scripts/stop-linux.sh
- Windows: scripts/stop-windows.ps1

## Backend tests

From backend/:

    uv run pytest
    PM_BASE_URL=http://127.0.0.1:8000 uv run pytest   # includes integration tests
