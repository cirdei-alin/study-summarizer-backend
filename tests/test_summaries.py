import pytest

from app.services import ai


def upload_test_file(client, content=b"Continutul cursului"):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs de test"},
        files={"file": ("curs.txt", content, "text/plain")},
    )
    return response.json()["id"]


def test_summarize_document(client):
    document_id = upload_test_file(client, content=b"Prima idee\nA doua idee")

    response = client.post(f"/api/documents/{document_id}/summarize", json={})

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "summarized"
    assert data["summaryType"] == "concise"
    assert data["summary"].startswith("[Rezumat de test")
    assert "- Prima idee" in data["summary"]
    assert data["summarizedAt"] is not None


@pytest.mark.parametrize("summary_type", list(ai.PROMPTS))
def test_summarize_with_every_type(client, summary_type):
    document_id = upload_test_file(client)

    response = client.post(
        f"/api/documents/{document_id}/summarize", json={"summaryType": summary_type}
    )

    assert response.status_code == 200
    assert response.json()["summaryType"] == summary_type


def test_summary_is_saved(client):
    document_id = upload_test_file(client)
    client.post(f"/api/documents/{document_id}/summarize", json={})

    response = client.get(f"/api/documents/{document_id}")

    assert response.json()["summary"].startswith("[Rezumat de test")


def test_summarize_rejects_unknown_type(client):
    document_id = upload_test_file(client)

    response = client.post(
        f"/api/documents/{document_id}/summarize", json={"summaryType": "lung"}
    )

    assert response.status_code == 422


def test_summarize_document_without_file(client):
    response = client.post("/api/documents/1/summarize", json={})

    assert response.status_code == 400


def test_summarize_missing_document(client):
    response = client.post("/api/documents/999/summarize", json={})

    assert response.status_code == 404


def test_summarize_when_ai_fails(client, monkeypatch):
    def broken_summarize(text, summary_type):
        raise ai.SummaryError("AI is down")

    monkeypatch.setattr(ai, "summarize", broken_summarize)
    document_id = upload_test_file(client)

    response = client.post(f"/api/documents/{document_id}/summarize", json={})

    assert response.status_code == 503
