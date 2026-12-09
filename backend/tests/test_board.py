import pytest
from fastapi.testclient import TestClient

from app import main

ALICE = {"X-User": "alice"}
BOB = {"X-User": "bob"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "pm.db")
    with TestClient(main.app) as test_client:
        yield test_client


def board(client, headers=ALICE):
    response = client.get("/api/board", headers=headers)
    assert response.status_code == 200
    return response.json()


def column_ids(client, headers=ALICE):
    return [column["id"] for column in board(client, headers)["columns"]]


def add_card(client, column_id, title, headers=ALICE, **extra):
    response = client.post(
        "/api/cards",
        json={"column_id": int(column_id), "title": title, **extra},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def titles(client, column_index=0, headers=ALICE):
    data = board(client, headers)
    column = data["columns"][column_index]
    return [data["cards"][card_id]["title"] for card_id in column["cardIds"]]


def test_new_user_gets_empty_seeded_board(client):
    data = board(client)
    assert data["board"]["title"] == "My Board"
    assert [c["title"] for c in data["columns"]] == [
        "Backlog", "Discovery", "In Progress", "Review", "Done",
    ]
    assert [c["position"] for c in data["columns"]] == [0, 1, 2, 3, 4]
    assert all(c["cardIds"] == [] for c in data["columns"])
    assert data["cards"] == {}


def test_x_user_header_is_required(client):
    assert client.get("/api/board").status_code == 400


def test_rename_column(client):
    column_id = column_ids(client)[0]
    response = client.patch(f"/api/columns/{column_id}", json={"title": " Ideas "}, headers=ALICE)
    assert response.status_code == 204
    assert board(client)["columns"][0]["title"] == "Ideas"


@pytest.mark.parametrize("body", [{}, {"title": "  "}, {"title": "x" * 201}, {"title": "A", "position": 2}])
def test_rename_column_validation(client, body):
    column_id = column_ids(client)[0]
    assert client.patch(f"/api/columns/{column_id}", json=body, headers=ALICE).status_code == 422


def test_create_card_appends_and_returns_id(client):
    backlog = column_ids(client)[0]
    first = add_card(client, backlog, "One", details="d")
    add_card(client, backlog, "Two")
    data = board(client)
    assert data["cards"][first] == {"id": first, "title": "One", "details": "d"}
    assert titles(client) == ["One", "Two"]


def test_create_card_at_position_shifts_others(client):
    backlog = column_ids(client)[0]
    for name in ("A", "B", "C"):
        add_card(client, backlog, name)
    add_card(client, backlog, "X", position=1)
    add_card(client, backlog, "Y", position=99)
    assert titles(client) == ["A", "X", "B", "C", "Y"]


@pytest.mark.parametrize(
    "body",
    [{"title": ""}, {"title": "   "}, {"title": "x" * 201}, {"title": "A", "details": "x" * 5001},
     {"title": "A", "position": -1}, {}],
)
def test_create_card_validation(client, body):
    backlog = int(column_ids(client)[0])
    response = client.post("/api/cards", json={"column_id": backlog, **body}, headers=ALICE)
    assert response.status_code == 422
    assert board(client)["cards"] == {}


def test_update_title_and_details(client):
    card = add_card(client, column_ids(client)[0], "Old")
    assert client.patch(f"/api/cards/{card}", json={"title": "New", "details": "More"}, headers=ALICE).status_code == 204
    assert board(client)["cards"][card] == {"id": card, "title": "New", "details": "More"}
    assert client.patch(f"/api/cards/{card}", json={"title": None}, headers=ALICE).status_code == 422


def test_reorder_within_column(client):
    backlog = column_ids(client)[0]
    ids = {name: add_card(client, backlog, name) for name in ("A", "B", "C", "D")}
    client.patch(f"/api/cards/{ids['A']}", json={"position": 2}, headers=ALICE)
    assert titles(client) == ["B", "C", "A", "D"]
    client.patch(f"/api/cards/{ids['D']}", json={"position": 0}, headers=ALICE)
    assert titles(client) == ["D", "B", "C", "A"]
    client.patch(f"/api/cards/{ids['D']}", json={"position": 99}, headers=ALICE)
    assert titles(client) == ["B", "C", "A", "D"]


def test_move_between_columns_keeps_positions_contiguous(client):
    backlog, discovery = column_ids(client)[:2]
    a, b, _ = (add_card(client, backlog, name) for name in "ABC")
    add_card(client, discovery, "X")
    add_card(client, discovery, "Y")

    client.patch(f"/api/cards/{b}", json={"column_id": int(discovery), "position": 1}, headers=ALICE)
    assert titles(client, 0) == ["A", "C"]
    assert titles(client, 1) == ["X", "B", "Y"]

    # No position: goes to the end of the target column.
    client.patch(f"/api/cards/{a}", json={"column_id": int(discovery)}, headers=ALICE)
    assert titles(client, 0) == ["C"]
    assert titles(client, 1) == ["X", "B", "Y", "A"]


def test_delete_card_closes_the_gap(client):
    backlog = column_ids(client)[0]
    a, _, _ = (add_card(client, backlog, name) for name in "ABC")
    assert client.delete(f"/api/cards/{a}", headers=ALICE).status_code == 204
    assert titles(client) == ["B", "C"]
    add_card(client, backlog, "D", position=0)
    assert titles(client) == ["D", "B", "C"]


def test_unknown_ids_return_404(client):
    assert client.patch("/api/cards/999", json={"title": "x"}, headers=ALICE).status_code == 404
    assert client.delete("/api/cards/999", headers=ALICE).status_code == 404
    assert client.patch("/api/columns/999", json={"title": "x"}, headers=ALICE).status_code == 404
    assert client.post("/api/cards", json={"column_id": 999, "title": "x"}, headers=ALICE).status_code == 404


def test_move_to_unknown_column_changes_nothing(client):
    backlog = column_ids(client)[0]
    card = add_card(client, backlog, "A")
    response = client.patch(f"/api/cards/{card}", json={"title": "Changed", "column_id": 999}, headers=ALICE)
    assert response.status_code == 404
    assert titles(client) == ["A"]


def test_users_cannot_touch_each_others_data(client):
    alice_backlog = column_ids(client, ALICE)[0]
    bob_backlog = column_ids(client, BOB)[0]
    assert alice_backlog != bob_backlog
    card = add_card(client, alice_backlog, "Private")

    assert client.patch(f"/api/cards/{card}", json={"title": "Hacked"}, headers=BOB).status_code == 404
    assert client.delete(f"/api/cards/{card}", headers=BOB).status_code == 404
    assert client.patch(f"/api/columns/{alice_backlog}", json={"title": "Hacked"}, headers=BOB).status_code == 404
    assert client.post("/api/cards", json={"column_id": int(alice_backlog), "title": "x"}, headers=BOB).status_code == 404
    mine = add_card(client, bob_backlog, "Mine", headers=BOB)
    assert client.patch(
        f"/api/cards/{mine}", json={"column_id": int(alice_backlog)}, headers=BOB
    ).status_code == 404

    assert titles(client, 0, ALICE) == ["Private"]
    assert titles(client, 0, BOB) == ["Mine"]


def test_data_survives_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "pm.db")
    with TestClient(main.app) as first:
        add_card(first, column_ids(first)[0], "Kept")
    with TestClient(main.app) as second:
        assert titles(second) == ["Kept"]
