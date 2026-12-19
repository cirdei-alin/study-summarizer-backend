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


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "necunoscut")

    with pytest.raises(ai.SummaryError):
        ai.summarize("Textul cursului", "concise")