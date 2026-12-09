from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# The Docker image copies the frontend static export here.
STATIC_DIR = Path(__file__).parent.parent / "static"

app = FastAPI(title="Project Management MVP")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/hello")
def hello() -> dict[str, str]:
    return {"message": "hello"}


# Mounted last so the routes above take priority.
# It is absent outside Docker, where only the API is served.
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
