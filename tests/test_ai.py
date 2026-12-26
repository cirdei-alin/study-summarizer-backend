from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import ai


def test_fake_summary_uses_the_first_lines(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "fake")
    text = "Titlul cursului\n\nPrima idee\nA doua idee"

    summary = ai.summarize(text, "concise")

    assert summary.startswith("[Rezumat de test")
    assert "- Titlul cursului" in summary
    assert "- A doua idee" in summary


def test_claude_requires_api_key(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "claude")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ai.SummaryError):
        ai.summarize("Textul cursului", "concise")


@pytest.mark.parametrize(
    "text, stop_reason, expected_note",
    [
        ("Curs scurt", "end_turn", None),
        ("a" * (ai.MAX_TEXT_LENGTH + 1), "end_turn", "doar prima parte"),
        ("Curs scurt", "max_tokens", "este incomplet"),
    ],
)
def test_claude_summary_says_when_something_was_cut(
    monkeypatch, text, stop_reason, expected_note
):
    response = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Rezumat")],
        stop_reason=stop_reason,
    )
    client = Mock()
    client.messages.create.return_value = response
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **options: client)
    monkeypatch.setenv("AI_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "cheie-de-test")

    summary = ai.summarize(text, "concise")

    if expected_note is None:
        assert summary == "Rezumat"
    else:
        assert expected_note in summary


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "necunoscut")

    with pytest.raises(ai.SummaryError):
        ai.summarize("Textul cursului", "concise")
