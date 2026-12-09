import json
import sqlite3
from pathlib import Path

import pytest

SCHEMA = json.loads(
    (Path(__file__).parents[2] / "docs" / "kanban-schema.json").read_text()
)


@pytest.fixture
def db():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    for name, table in SCHEMA["tables"].items():
        parts = [f"{column} {spec}" for column, spec in table["columns"].items()]
        parts += table.get("constraints", [])
        connection.execute(f"CREATE TABLE {name} ({', '.join(parts)})")
    for name, target in SCHEMA["indexes"].items():
        connection.execute(f"CREATE INDEX {name} ON {target}")

    connection.execute("INSERT INTO users VALUES (1, 'user')")
    connection.execute("INSERT INTO boards VALUES (1, 1, 'My Board')")
    connection.execute("INSERT INTO columns VALUES (1, 1, 'Backlog', 0)")
    connection.execute("INSERT INTO cards VALUES (1, 1, 'Card', '', 0)")
    yield connection
    connection.close()


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO users (username) VALUES ('user')",
        "INSERT INTO boards (user_id, title) VALUES (1, 'Second board')",
        "INSERT INTO columns (board_id, title, position) VALUES (1, 'Other', 0)",
        "INSERT INTO cards (column_id, title, position) VALUES (99, 'Orphan', 0)",
    ],
    ids=["duplicate username", "second board", "duplicate position", "unknown column"],
)
def test_rejects_invalid_rows(db, statement):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(statement)


def test_deleting_a_user_removes_their_data(db):
    db.execute("DELETE FROM users WHERE id = 1")
    for table in ("boards", "columns", "cards"):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)


def test_card_ids_are_not_reused(db):
    db.execute("DELETE FROM cards WHERE id = 1")
    cursor = db.execute(
        "INSERT INTO cards (column_id, title, position) VALUES (1, 'New', 0)"
    )
    assert cursor.lastrowid == 2
