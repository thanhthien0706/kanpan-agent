import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from app import ai

# The Docker image copies the frontend static export here.
STATIC_DIR = Path(__file__).parent.parent / "static"
# Same relative layout in the repo and in the Docker image.
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "docs" / "kanban-schema.json"
DB_PATH = Path(os.environ.get("PM_DB_PATH", Path(__file__).parent.parent / "data" / "pm.db"))

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Details = Annotated[str, StringConstraints(max_length=5000)]
END = 2**31  # "after the last card"; open_gap clamps it


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = json.loads(SCHEMA_PATH.read_text())
    connection = sqlite3.connect(DB_PATH)
    try:
        if connection.execute("PRAGMA user_version").fetchone()[0] == 0:
            for name, table in schema["tables"].items():
                parts = [f"{column} {spec}" for column, spec in table["columns"].items()]
                parts += table.get("constraints", [])
                connection.execute(f"CREATE TABLE {name} ({', '.join(parts)})")
            for name, target in schema["indexes"].items():
                connection.execute(f"CREATE INDEX {name} ON {target}")
            connection.execute(f"PRAGMA user_version = {schema['version']}")
            connection.commit()
    finally:
        connection.close()


def get_db() -> Iterator[sqlite3.Connection]:
    # FastAPI may run this dependency and the route on different worker threads.
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]


def get_user_id(db: Db, x_user: Annotated[str | None, Header()] = None) -> int:
    """Identify the user by the X-User header; create the user and a seeded board on first use."""
    username = (x_user or "").strip()
    if not username:
        raise HTTPException(400, "X-User header is required")
    row = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if row:
        return row[0]
    seed = json.loads(SCHEMA_PATH.read_text())["seed"]
    user_id = db.execute("INSERT INTO users (username) VALUES (?)", (username,)).lastrowid
    board_id = db.execute(
        "INSERT INTO boards (user_id, title) VALUES (?, ?)", (user_id, seed["board_title"])
    ).lastrowid
    db.executemany(
        "INSERT INTO columns (board_id, title, position) VALUES (?, ?, ?)",
        [(board_id, title, i) for i, title in enumerate(seed["column_titles"])],
    )
    return user_id


UserId = Annotated[int, Depends(get_user_id)]


class ColumnUpdate(BaseModel):
    # Columns are fixed: rename only.
    model_config = ConfigDict(extra="forbid")
    title: Title


class CardCreate(BaseModel):
    column_id: int
    title: Title
    details: Details = ""
    position: int | None = Field(default=None, ge=0)


class CardUpdate(BaseModel):
    title: Title | None = None
    details: Details | None = None
    column_id: int | None = None
    position: int | None = Field(default=None, ge=0)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    history: list[ChatMessage] = []
    apply_updates: bool = True


def owned_column(db: sqlite3.Connection, user_id: int, column_id: int) -> int:
    row = db.execute(
        "SELECT columns.id FROM columns JOIN boards ON boards.id = columns.board_id "
        "WHERE columns.id = ? AND boards.user_id = ?",
        (column_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Column not found")
    return row[0]


def owned_card(db: sqlite3.Connection, user_id: int, card_id: int) -> tuple[int, int]:
    """Return the card's (column_id, position)."""
    row = db.execute(
        "SELECT cards.column_id, cards.position FROM cards "
        "JOIN columns ON columns.id = cards.column_id "
        "JOIN boards ON boards.id = columns.board_id "
        "WHERE cards.id = ? AND boards.user_id = ?",
        (card_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Card not found")
    return row


def close_gap(db: sqlite3.Connection, column_id: int, position: int) -> None:
    db.execute(
        "UPDATE cards SET position = position - 1 WHERE column_id = ? AND position > ?",
        (column_id, position),
    )


def open_gap(db: sqlite3.Connection, column_id: int, position: int) -> int:
    """Shift cards at or after position up one slot; return the position, clamped to the end."""
    # A card being moved is parked at position -1 and not counted.
    count = db.execute(
        "SELECT COUNT(*) FROM cards WHERE column_id = ? AND position >= 0", (column_id,)
    ).fetchone()[0]
    position = min(position, count)
    db.execute(
        "UPDATE cards SET position = position + 1 WHERE column_id = ? AND position >= ?",
        (column_id, position),
    )
    return position


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Project Management MVP", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/hello")
def hello() -> dict[str, str]:
    return {"message": "hello"}


def board_payload(db: sqlite3.Connection, user_id: int) -> dict:
    board = db.execute("SELECT id, title FROM boards WHERE user_id = ?", (user_id,)).fetchone()
    columns = db.execute(
        "SELECT id, title, position FROM columns WHERE board_id = ? ORDER BY position",
        (board[0],),
    ).fetchall()
    cards = db.execute(
        "SELECT cards.id, cards.column_id, cards.title, cards.details FROM cards "
        "JOIN columns ON columns.id = cards.column_id "
        "WHERE columns.board_id = ? ORDER BY cards.position",
        (board[0],),
    ).fetchall()
    card_ids: dict[int, list[str]] = {column[0]: [] for column in columns}
    for card_id, column_id, _, _ in cards:
        card_ids[column_id].append(str(card_id))
    return {
        "board": {"id": str(board[0]), "title": board[1]},
        "columns": [
            {"id": str(id), "title": title, "position": position, "cardIds": card_ids[id]}
            for id, title, position in columns
        ],
        "cards": {
            str(id): {"id": str(id), "title": title, "details": details}
            for id, _, title, details in cards
        },
    }


def create_card_row(db: sqlite3.Connection, user_id: int, body: CardCreate) -> int:
    owned_column(db, user_id, body.column_id)
    position = open_gap(db, body.column_id, END if body.position is None else body.position)
    return db.execute(
        "INSERT INTO cards (column_id, title, details, position) VALUES (?, ?, ?, ?)",
        (body.column_id, body.title, body.details, position),
    ).lastrowid


def update_card_row(db: sqlite3.Connection, user_id: int, card_id: int, body: CardUpdate) -> None:
    column_id, position = owned_card(db, user_id, card_id)
    sent = body.model_fields_set
    if any(getattr(body, field) is None for field in sent & {"title", "details", "column_id"}):
        raise HTTPException(422, "title, details and column_id cannot be null")
    if "title" in sent:
        db.execute("UPDATE cards SET title = ? WHERE id = ?", (body.title, card_id))
    if "details" in sent:
        db.execute("UPDATE cards SET details = ? WHERE id = ?", (body.details, card_id))
    if body.column_id is not None or body.position is not None:
        target = column_id if body.column_id is None else owned_column(db, user_id, body.column_id)
        db.execute("UPDATE cards SET position = -1 WHERE id = ?", (card_id,))
        close_gap(db, column_id, position)
        # Without a position, a card moved to another column goes last; in its own column it stays put.
        if body.position is not None:
            wanted = body.position
        else:
            wanted = position if target == column_id else END
        new_position = open_gap(db, target, wanted)
        db.execute(
            "UPDATE cards SET column_id = ?, position = ? WHERE id = ?",
            (target, new_position, card_id),
        )


def delete_card_row(db: sqlite3.Connection, user_id: int, card_id: int) -> None:
    column_id, position = owned_card(db, user_id, card_id)
    db.execute("DELETE FROM cards WHERE id = ?", (card_id,))
    close_gap(db, column_id, position)


@app.get("/api/board")
def get_board(db: Db, user_id: UserId) -> dict:
    return board_payload(db, user_id)


@app.patch("/api/columns/{column_id}", status_code=204)
def rename_column(column_id: int, body: ColumnUpdate, db: Db, user_id: UserId) -> Response:
    owned_column(db, user_id, column_id)
    db.execute("UPDATE columns SET title = ? WHERE id = ?", (body.title, column_id))
    return Response(status_code=204)


@app.post("/api/cards", status_code=201)
def create_card(body: CardCreate, db: Db, user_id: UserId) -> dict[str, str]:
    return {"id": str(create_card_row(db, user_id, body))}


@app.patch("/api/cards/{card_id}", status_code=204)
def update_card(card_id: int, body: CardUpdate, db: Db, user_id: UserId) -> Response:
    update_card_row(db, user_id, card_id, body)
    return Response(status_code=204)


@app.delete("/api/cards/{card_id}", status_code=204)
def delete_card(card_id: int, db: Db, user_id: UserId) -> Response:
    delete_card_row(db, user_id, card_id)
    return Response(status_code=204)


SYSTEM_PROMPT = """You are the assistant in a Kanban project management app. Help the user with their board.
You can change the board by returning actions. Only return actions when the user asks for a change; \
for questions, summaries or chat, return an empty actions list.
Actions (set unused fields to null):
- create_card: column_id, title, optional details and position (0 is the top; null puts it last)
- update_card: card_id, and a new title and/or details
- move_card: card_id, and column_id and/or position (null column_id keeps the card in its column)
- delete_card: card_id
Use only the ids in the board below. Cards you create in this reply have no id yet, so do not refer to them in other actions.
Keep "response" short and plain: say what you did or answer the question.
Refer to cards and columns by title and never show ids to the user. Describe only what is in the current board, which is sent with each message and is more recent than the earlier conversation."""


def board_for_ai(board: dict) -> str:
    columns = [
        {
            "id": int(column["id"]),
            "title": column["title"],
            "cards": [
                {"id": int(i), "title": board["cards"][i]["title"], "details": board["cards"][i]["details"]}
                for i in column["cardIds"]
            ],
        }
        for column in board["columns"]
    ]
    return json.dumps({"title": board["board"]["title"], "columns": columns})


def apply_action(db: sqlite3.Connection, user_id: int, action: ai.Action) -> None:
    fields = {"title": action.title, "details": action.details,
              "column_id": action.column_id, "position": action.position}
    given = {name: value for name, value in fields.items() if value is not None}
    match action.type:
        case "create_card":
            create_card_row(db, user_id, CardCreate(**given))
        case "update_card" | "move_card":
            given.pop("column_id", None) if action.type == "update_card" else None
            update_card_row(db, user_id, action.card_id, CardUpdate(**given))
        case "delete_card":
            delete_card_row(db, user_id, action.card_id)


@app.post("/api/chat")
def chat(body: ChatRequest, db: Db, user_id: UserId) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *[m.model_dump() for m in body.history],
        # Right before the new message, so it outweighs what older turns said about the board.
        {"role": "system", "content": f"Current board:\n{board_for_ai(board_payload(db, user_id))}"},
        {"role": "user", "content": body.message},
    ]
    try:
        reply = ai.ask_reply(messages)
    except ai.AIError as error:
        raise HTTPException(error.status_code, str(error)) from error

    result = {
        "response": reply.response,
        "actions": [a.model_dump() for a in reply.actions],
        "model": ai.MODEL,
    }
    if body.apply_updates:
        # All or nothing: one bad action raises, and get_db rolls back the ones before it.
        for number, action in enumerate(reply.actions, start=1):
            try:
                apply_action(db, user_id, action)
            except (HTTPException, ValidationError) as error:
                detail = error.detail if isinstance(error, HTTPException) else "invalid values"
                raise HTTPException(502, f"The AI sent a bad action (#{number}, {action.type}): {detail}") from error
        result["board"] = board_payload(db, user_id)
    return result


# Mounted last so the routes above take priority.
# It is absent outside Docker, where only the API is served.
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
