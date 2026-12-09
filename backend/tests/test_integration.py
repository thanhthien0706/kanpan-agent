import os
import re
import uuid

import httpx2
import pytest

BASE_URL = os.environ.get("PM_BASE_URL")

pytestmark = pytest.mark.skipif(not BASE_URL, reason="PM_BASE_URL is not set")


def test_root_serves_frontend():
    response = httpx2.get(f"{BASE_URL}/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Welcome back" in response.text


def test_frontend_assets_load():
    html = httpx2.get(f"{BASE_URL}/").text
    assets = set(re.findall(r'(?:src|href)="(/_next/[^"]+)"', html))
    assert any(".js" in asset for asset in assets)
    assert any(".css" in asset for asset in assets)
    for asset in assets:
        assert httpx2.get(f"{BASE_URL}{asset}").status_code == 200, asset


def test_hello_returns_json():
    response = httpx2.get(f"{BASE_URL}/api/hello")
    assert response.status_code == 200
    assert response.json() == {"message": "hello"}


def test_board_flow_persists():
    headers = {"X-User": f"it-{uuid.uuid4().hex[:8]}"}
    board = httpx2.get(f"{BASE_URL}/api/board", headers=headers).json()
    backlog, discovery = (int(c["id"]) for c in board["columns"][:2])

    rename = httpx2.patch(f"{BASE_URL}/api/columns/{backlog}", json={"title": "Ideas"}, headers=headers)
    assert rename.status_code == 204

    created = httpx2.post(
        f"{BASE_URL}/api/cards",
        json={"column_id": backlog, "title": "First", "details": "d"},
        headers=headers,
    )
    assert created.status_code == 201
    card_id = created.json()["id"]
    edit = httpx2.patch(f"{BASE_URL}/api/cards/{card_id}", json={"title": "Edited"}, headers=headers)
    move = httpx2.patch(
        f"{BASE_URL}/api/cards/{card_id}", json={"column_id": discovery, "position": 0}, headers=headers
    )
    assert edit.status_code == move.status_code == 204

    board = httpx2.get(f"{BASE_URL}/api/board", headers=headers).json()
    assert board["columns"][0]["title"] == "Ideas"
    assert board["columns"][0]["cardIds"] == []
    assert board["columns"][1]["cardIds"] == [card_id]
    assert board["cards"][card_id]["title"] == "Edited"

    assert httpx2.delete(f"{BASE_URL}/api/cards/{card_id}", headers=headers).status_code == 204
    board = httpx2.get(f"{BASE_URL}/api/board", headers=headers).json()
    assert board["cards"] == {}


def test_another_users_ids_are_not_found():
    owner = {"X-User": f"it-{uuid.uuid4().hex[:8]}"}
    other = {"X-User": f"it-{uuid.uuid4().hex[:8]}"}
    column = int(httpx2.get(f"{BASE_URL}/api/board", headers=owner).json()["columns"][0]["id"])
    card = httpx2.post(
        f"{BASE_URL}/api/cards", json={"column_id": column, "title": "Mine"}, headers=owner
    ).json()["id"]
    assert httpx2.delete(f"{BASE_URL}/api/cards/{card}", headers=other).status_code == 404


def test_live_chat_answers_2_plus_2():
    response = httpx2.post(
        f"{BASE_URL}/api/chat",
        json={"message": "What is 2+2? Answer with just the number.", "history": []},
        headers={"X-User": f"it-{uuid.uuid4().hex[:8]}"},
        timeout=90,
    )
    if response.status_code == 500 and "OPENROUTER_API_KEY" in response.text:
        pytest.skip("the server has no OPENROUTER_API_KEY")
    assert response.status_code == 200, response.text
    assert "4" in response.json()["response"]


def test_live_chat_creates_a_card():
    headers = {"X-User": f"it-{uuid.uuid4().hex[:8]}"}
    column = httpx2.get(f"{BASE_URL}/api/board", headers=headers).json()["columns"][0]
    response = httpx2.post(
        f"{BASE_URL}/api/chat",
        json={
            "message": 'Create a card titled "Live test card" in the Backlog column.',
            "history": [],
            "apply_updates": True,
        },
        headers=headers,
        timeout=90,
    )
    if response.status_code == 500 and "OPENROUTER_API_KEY" in response.text:
        pytest.skip("the server has no OPENROUTER_API_KEY")
    assert response.status_code == 200, response.text
    assert any(a["type"] == "create_card" for a in response.json()["actions"])

    board = httpx2.get(f"{BASE_URL}/api/board", headers=headers).json()
    assert board["columns"][0]["id"] == column["id"]
    titles = [board["cards"][i]["title"] for i in board["columns"][0]["cardIds"]]
    assert "Live test card" in titles
