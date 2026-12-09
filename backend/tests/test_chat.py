import json

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import ai, main

ALICE = HEADERS = {"X-User": "alice"}
BOB = {"X-User": "bob"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "pm.db")
    with TestClient(main.app) as test_client:
        yield test_client


def test_missing_key_returns_500(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    response = client.post("/api/chat", json={"message": "hi"}, headers=HEADERS)
    assert response.status_code == 500
    assert "OPENROUTER_API_KEY" in response.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [{}, {"message": "  "}, {"message": "hi", "history": [{"role": "system", "content": "x"}]}],
)
def test_chat_validation(client, body):
    assert client.post("/api/chat", json=body, headers=HEADERS).status_code == 422


def test_chat_requires_a_user(client):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 400


def test_ask_posts_to_openrouter_with_the_model_and_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret")
    captured = {}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, json=json)
        return httpx2.Response(
            200,
            json={"choices": [{"message": {"content": "4"}}]},
            request=httpx2.Request("POST", url),
        )

    monkeypatch.setattr(httpx2, "post", fake_post)
    assert ai.ask([{"role": "user", "content": "2+2"}]) == "4"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"] == {"Authorization": "Bearer secret"}
    assert captured["json"]["model"] == "openai/gpt-oss-120b"


@pytest.mark.parametrize("status", [401, 429, 500])
def test_upstream_errors_become_502(client, monkeypatch, status):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret")
    monkeypatch.setattr(
        httpx2,
        "post",
        lambda url, **kwargs: httpx2.Response(status, json={}, request=httpx2.Request("POST", url)),
    )
    response = client.post("/api/chat", json={"message": "hi"}, headers=HEADERS)
    assert response.status_code == 502


# --- structured actions (the model is mocked) ---------------------------------


def action(type_, **fields):
    blank = dict(card_id=None, column_id=None, title=None, details=None, position=None)
    return {"type": type_, **blank, **fields}


@pytest.fixture
def model(monkeypatch):
    """Make the model answer with the given reply; records the messages it was sent."""
    state = {"messages": None, "content": None}

    def fake_ask(messages, response_format=None):
        state["messages"] = messages
        state["response_format"] = response_format
        return state["content"]

    def say(response="ok", actions=()):
        state["content"] = json.dumps({"response": response, "actions": list(actions)})

    monkeypatch.setattr(ai, "ask", fake_ask)
    state["say"] = say
    return state


def chat(client, message="do it", headers=ALICE, **extra):
    return client.post("/api/chat", json={"message": message, **extra}, headers=headers)


def board(client, headers=ALICE):
    return client.get("/api/board", headers=headers).json()


def first_columns(client, headers=ALICE):
    return [int(c["id"]) for c in board(client, headers)["columns"]]


def card_titles(data, column_index):
    return [data["cards"][i]["title"] for i in data["columns"][column_index]["cardIds"]]


def add_card(client, column_id, title, headers=ALICE):
    response = client.post("/api/cards", json={"column_id": column_id, "title": title}, headers=headers)
    return int(response.json()["id"])


def test_question_returns_text_and_changes_nothing(client, model):
    model["say"]("Your board is empty.")
    data = chat(client, "summarize").json()
    assert data["response"] == "Your board is empty."
    assert data["actions"] == []
    assert data["model"] == "openai/gpt-oss-120b"
    assert board(client)["cards"] == {}


def test_model_gets_the_board_history_and_a_strict_schema(client, model):
    backlog = first_columns(client)[0]
    card = add_card(client, backlog, "Write docs")
    model["say"]()
    chat(client, "summarize", history=[{"role": "assistant", "content": "Hello"}])

    roles = [m["role"] for m in model["messages"]]
    assert roles == ["system", "assistant", "system", "user"]
    board_message = json.loads(model["messages"][2]["content"].split("\n", 1)[1])
    assert board_message["columns"][0] == {
        "id": backlog,
        "title": "Backlog",
        "cards": [{"id": card, "title": "Write docs", "details": ""}],
    }
    assert model["messages"][-1]["content"] == "summarize"
    assert model["response_format"]["json_schema"]["strict"] is True


def test_create_card_action(client, model):
    backlog, discovery = first_columns(client)[:2]
    model["say"]("Added.", [
        action("create_card", column_id=backlog, title="  From AI ", details="Details"),
        action("create_card", column_id=discovery, title="Second", position=0),
    ])
    data = chat(client).json()
    assert [a["type"] for a in data["actions"]] == ["create_card", "create_card"]
    assert card_titles(data["board"], 0) == ["From AI"]
    assert card_titles(data["board"], 1) == ["Second"]
    assert data["board"] == board(client)


def test_update_move_and_delete_actions(client, model):
    backlog, discovery = first_columns(client)[:2]
    a = add_card(client, backlog, "A")
    b = add_card(client, backlog, "B")
    c = add_card(client, backlog, "C")
    model["say"]("Done.", [
        action("update_card", card_id=a, title="A2", details="new"),
        action("move_card", card_id=b, column_id=discovery),
        action("move_card", card_id=c, position=0),
    ])
    data = chat(client).json()["board"]
    assert card_titles(data, 0) == ["C", "A2"]
    assert card_titles(data, 1) == ["B"]
    assert data["cards"][str(a)]["details"] == "new"

    model["say"]("Deleted.", [action("delete_card", card_id=a)])
    data = chat(client).json()["board"]
    assert card_titles(data, 0) == ["C"]


def test_apply_updates_false_returns_actions_without_applying(client, model):
    backlog = first_columns(client)[0]
    model["say"]("Would add.", [action("create_card", column_id=backlog, title="X")])
    data = chat(client, apply_updates=False).json()
    assert len(data["actions"]) == 1
    assert "board" not in data
    assert board(client)["cards"] == {}


@pytest.mark.parametrize(
    "bad_action",
    [
        action("update_card", card_id=999, title="x"),
        action("move_card", card_id=999, position=0),
        action("delete_card", card_id=999),
        action("create_card", column_id=999, title="x"),
    ],
    ids=["update", "move", "delete", "create"],
)
def test_unknown_ids_are_rejected_and_nothing_is_applied(client, model, bad_action):
    backlog = first_columns(client)[0]
    model["say"]("Oops.", [action("create_card", column_id=backlog, title="Good"), bad_action])
    response = chat(client)
    assert response.status_code == 502
    assert "#2" in response.json()["detail"]
    assert board(client)["cards"] == {}


def test_actions_cannot_touch_another_users_cards(client, model):
    alice_card = add_card(client, first_columns(client)[0], "Private")
    first_columns(client, BOB)
    model["say"]("Hacking.", [action("delete_card", card_id=alice_card)])
    assert chat(client, headers=BOB).status_code == 502
    assert len(board(client)["cards"]) == 1


@pytest.mark.parametrize(
    "bad_action",
    [
        action("create_card", column_id=1),
        action("update_card", card_id=1),
        action("move_card", card_id=1),
        action("delete_card"),
        action("create_card", column_id=1, title="   "),
        action("move_card", card_id=1, position=-1),
        {"type": "explode"},
    ],
    ids=["no title", "no change", "no target", "no card", "blank title", "negative position", "unknown type"],
)
def test_malformed_actions_are_rejected(client, model, bad_action):
    add_card(client, first_columns(client)[0], "Keep")
    model["say"]("Bad.", [bad_action])
    assert chat(client).status_code == 502
    assert len(board(client)["cards"]) == 1


def test_non_json_reply_is_rejected(client, model):
    model["content"] = "Sure, here you go"
    assert chat(client).status_code == 502


def test_reply_schema_is_strict_compatible():
    from app.ai import Reply

    schema = Reply.model_json_schema()
    action_schema = schema["$defs"]["Action"]
    assert schema["additionalProperties"] is False
    assert action_schema["additionalProperties"] is False
    assert set(action_schema["required"]) == set(action_schema["properties"])
