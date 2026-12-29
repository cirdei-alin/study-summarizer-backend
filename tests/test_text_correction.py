import pytest

from app.services import ai


def upload_text(client, text="Cantitate de energie"):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs de test"},
        files={"file": ("curs.txt", text.encode(), "text/plain")},
    )
    return response.json()["id"]


def correct_text(client, document_id, text):
    return client.patch(f"/api/documents/{document_id}", json={"extractedText": text})


def summarize(client, document_id):
    return client.post(f"/api/documents/{document_id}/summarize", json={})


def get_summary(client, document_id):
    return client.get(f"/api/documents/{document_id}").json()["summaries"][0]


def test_corrected_text_is_saved_and_used_by_the_summary(client):
    document_id = upload_text(client)

    response = correct_text(client, document_id, "  Cuantă de energie  ")

    assert response.status_code == 200
    assert response.json()["extractedText"] == "Cuantă de energie"
    assert response.json()["title"] == "Curs de test"
    assert "Cuantă de energie" in summarize(client, document_id).json()["content"]


def test_old_summary_is_kept_but_marked_as_outdated(client):
    document_id = upload_text(client)
    summarize(client, document_id)
    assert get_summary(client, document_id)["isOutdated"] is False

    correct_text(client, document_id, "Cuantă de energie")
    old_summary = get_summary(client, document_id)
    assert old_summary["isOutdated"] is True
    assert "Cantitate" in old_summary["content"]

    summarize(client, document_id)
    assert get_summary(client, document_id)["isOutdated"] is False


def test_saving_the_same_text_or_a_new_title_keeps_the_summary_valid(client):
    document_id = upload_text(client)
    summarize(client, document_id)

    correct_text(client, document_id, "Cantitate de energie")
    client.patch(f"/api/documents/{document_id}", json={"title": "Alt titlu"})

    assert get_summary(client, document_id)["isOutdated"] is False


def test_text_corrected_while_the_ai_works_makes_the_summary_outdated(
    client, monkeypatch
):
    document_id = upload_text(client)

    def summarize_slowly(text, summary_type):
        correct_text(client, document_id, "Cuantă de energie")
        return f"Rezumat din: {text}"

    monkeypatch.setattr(ai, "summarize", summarize_slowly)
    summarize(client, document_id)

    summary = get_summary(client, document_id)
    assert summary["content"] == "Rezumat din: Cantitate de energie"
    assert summary["isOutdated"] is True


@pytest.mark.parametrize("text", ["", "   ", "text\x00stricat", "a" * 1_000_001, 5])
def test_wrong_text_is_rejected(client, text):
    document_id = upload_text(client)

    assert correct_text(client, document_id, text).status_code == 422

    document = client.get(f"/api/documents/{document_id}").json()
    assert document["extractedText"] == "Cantitate de energie"
