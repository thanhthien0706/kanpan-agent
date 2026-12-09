import os
from typing import Literal

import httpx2
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"


class AIError(Exception):
    """The key is missing or OpenRouter could not answer."""

    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


class Action(BaseModel):
    """One board change. Fields a type does not use are null (strict structured output needs all of them)."""

    model_config = ConfigDict(extra="forbid")
    type: Literal["create_card", "update_card", "move_card", "delete_card"]
    card_id: int | None
    column_id: int | None
    title: str | None
    details: str | None
    position: int | None

    @model_validator(mode="after")
    def check_required_fields(self):
        required = {
            "create_card": ("column_id", "title"),
            "update_card": ("card_id",),
            "move_card": ("card_id",),
            "delete_card": ("card_id",),
        }[self.type]
        missing = [name for name in required if getattr(self, name) is None]
        if missing:
            raise ValueError(f"{self.type} needs {', '.join(missing)}")
        if self.type == "update_card" and self.title is None and self.details is None:
            raise ValueError("update_card needs a title or details")
        if self.type == "move_card" and self.column_id is None and self.position is None:
            raise ValueError("move_card needs a column_id or position")
        return self


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    response: str
    actions: list[Action]


def ask_reply(messages: list[dict[str, str]]) -> Reply:
    """Ask for a structured reply: text for the user plus board actions."""
    content = ask(
        messages,
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "kanban_reply", "strict": True, "schema": Reply.model_json_schema()},
        },
    )
    try:
        return Reply.model_validate_json(content)
    except ValidationError as error:
        raise AIError(f"The AI returned an invalid reply: {error}", 502) from error


def ask(messages: list[dict[str, str]], response_format: dict | None = None) -> str:
    """Send chat messages to OpenRouter and return the reply text."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise AIError("OPENROUTER_API_KEY is not set", 500)
    try:
        response = httpx2.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": MODEL, "messages": messages}
            | ({"response_format": response_format} if response_format else {}),
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"] or ""
    except (httpx2.HTTPError, KeyError, IndexError, ValueError) as error:
        raise AIError(f"OpenRouter request failed: {error}", 502) from error
