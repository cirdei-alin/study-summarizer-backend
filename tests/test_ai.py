from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import ai


def use_fake_claude(monkeypatch, answer, stop_reason="end_turn"):
    response = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=answer)],
        stop_reason=stop_reason,
    )
    client = Mock()
    client.messages.create.return_value = response
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **options: client)
    monkeypatch.setenv("AI_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "cheie-de-test")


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

    with pytest.raises(ai.AIError):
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
    use_fake_claude(monkeypatch, "Rezumat", stop_reason)

    summary = ai.summarize(text, "concise")

    if expected_note is None:
        assert summary == "Rezumat"
    else:
        assert expected_note in summary


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "necunoscut")

    with pytest.raises(ai.AIError):
        ai.summarize("Textul cursului", "concise")


@pytest.mark.parametrize(
    "answer, stop_reason, expected",
    [
        ("Legea lui Ohm", "end_turn", "Legea lui Ohm"),
        ("FARA_TEXT", "end_turn", ""),
        ("Curentul $I$", "end_turn", "Curentul $$I$$"),
        ("Text", "max_tokens", "Text\n\n[Textul a fost prea lung și este incomplet.]"),
    ],
)
def test_read_image(monkeypatch, answer, stop_reason, expected):
    use_fake_claude(monkeypatch, answer, stop_reason)

    assert ai.read_image(b"poza") == expected


@pytest.mark.parametrize(
    "text", ["Becul costă 5$ și fibra 10$.", "Unul costă 5$, iar 7$ altul."]
)
def test_prices_are_not_changed_into_formulas(text):
    assert ai.use_double_dollars(text) == text
