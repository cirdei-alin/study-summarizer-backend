import pytest

from app.services import ai


def upload_test_file(client, content=b"Continutul cursului"):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs de test"},
        files={"file": ("curs.txt", content, "text/plain")},
    )
    return response.json()["id"]


def summarize(client, document_id, summary_type="concise"):
    return client.post(
        f"/api/documents/{document_id}/summarize", json={"summaryType": summary_type}
    )


def test_summarize_document(client):
    document_id = upload_test_file(client, content=b"Prima idee\nA doua idee")

    response = summarize(client, document_id)

    assert response.status_code == 200
    data = response.json()
    assert data["summaryType"] == "concise"
    assert data["content"].startswith("[Rezumat de test")
    assert "- Prima idee" in data["content"]
    assert data["createdAt"] is not None


@pytest.mark.parametrize("summary_type", list(ai.PROMPTS))
def test_summarize_with_every_type(client, summary_type):
    document_id = upload_test_file(client)

    response = summarize(client, document_id, summary_type)

    assert response.status_code == 200
    assert response.json()["summaryType"] == summary_type


def test_summary_is_saved(client):
    document_id = upload_test_file(client)
    summarize(client, document_id)

    response = client.get(f"/api/documents/{document_id}")

    document = response.json()
    assert document["status"] == "summarized"
    assert len(document["summaries"]) == 1
    assert document["summaries"][0]["content"].startswith("[Rezumat de test")


def test_each_type_keeps_its_own_summary(client):
    document_id = upload_test_file(client)
    summarize(client, document_id, "flashcards")
    summarize(client, document_id, "glossary")

    summaries = client.get(f"/api/documents/{document_id}").json()["summaries"]

    assert [s["summaryType"] for s in summaries] == ["flashcards", "glossary"]


def test_summarizing_again_replaces_the_old_summary(client, monkeypatch):
    document_id = upload_test_file(client)
    summarize(client, document_id, "flashcards")

    monkeypatch.setattr(ai, "summarize", lambda text, summary_type: "Varianta noua")
    summarize(client, document_id, "flashcards")

    summaries = client.get(f"/api/documents/{document_id}").json()["summaries"]
    assert len(summaries) == 1
    assert summaries[0]["content"] == "Varianta noua"


def test_list_does_not_include_summaries(client):
    document_id = upload_test_file(client)
    summarize(client, document_id)

    documents = client.get("/api/documents").json()

    uploaded = next(d for d in documents if d["id"] == document_id)
    assert "summaries" not in uploaded


def test_summarize_rejects_unknown_type(client):
    document_id = upload_test_file(client)

    response = summarize(client, document_id, "lung")

    assert response.status_code == 422


def test_summarize_document_without_file(client):
    response = summarize(client, 1)

    assert response.status_code == 400


def test_summarize_missing_document(client):
    response = summarize(client, 999)

    assert response.status_code == 404


def test_summarize_when_ai_fails(client, monkeypatch):
    def broken_summarize(text, summary_type):
        raise ai.AIError("AI is down")

    monkeypatch.setattr(ai, "summarize", broken_summarize)
    document_id = upload_test_file(client)

    response = summarize(client, document_id)

    assert response.status_code == 503


def test_delete_document_with_summaries(client):
    document_id = upload_test_file(client)
    summarize(client, document_id)

    response = client.delete(f"/api/documents/{document_id}")

    assert response.status_code == 200
    assert client.get(f"/api/documents/{document_id}").status_code == 404


def test_document_deleted_while_it_is_summarized(client, monkeypatch):
    document_id = upload_test_file(client)

    def delete_then_summarize(text, summary_type):
        client.delete(f"/api/documents/{document_id}")
        return "Rezumat"

    monkeypatch.setattr(ai, "summarize", delete_then_summarize)

    response = summarize(client, document_id)

    assert response.status_code == 404


def test_the_document_shows_what_is_being_generated(client, monkeypatch):
    document_id = upload_test_file(client)
    seen = {}

    def check_while_working(text, summary_type):
        seen["generating"] = client.get(f"/api/documents/{document_id}").json()[
            "generating"
        ]
        seen["again"] = summarize(client, document_id).status_code
        return "Rezumat"

    monkeypatch.setattr(ai, "summarize", check_while_working)
    summarize(client, document_id)

    assert seen == {"generating": ["concise"], "again": 409}
    assert client.get(f"/api/documents/{document_id}").json()["generating"] == []


def test_a_failed_summary_can_be_requested_again(client, monkeypatch):
    def broken_summarize(text, summary_type):
        raise RuntimeError("unexpected")

    document_id = upload_test_file(client)
    with monkeypatch.context() as patch:
        patch.setattr(ai, "summarize", broken_summarize)
        with pytest.raises(RuntimeError):
            summarize(client, document_id)

    assert summarize(client, document_id).status_code == 200
