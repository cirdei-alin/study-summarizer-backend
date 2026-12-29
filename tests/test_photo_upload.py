from io import BytesIO

import pytest
from PIL import Image

from app.services import ai


def make_photo():
    buffer = BytesIO()
    Image.new("RGB", (200, 100), "white").save(buffer, format="JPEG")
    return buffer.getvalue()


def upload_photo(client, content, filename="tabla.jpg"):
    return client.post(
        "/api/documents/upload",
        data={"title": "Poza cu tabla"},
        files={"file": (filename, content)},
    )


def test_photo_is_read_and_can_be_summarized(client):
    response = upload_photo(client, make_photo(), "TABLA.JPG")
    assert response.status_code == 201
    document_id = response.json()["id"]

    summary = client.post(f"/api/documents/{document_id}/summarize", json={})

    assert "Text de test" in summary.json()["content"]


def test_text_is_shown_on_the_document_but_not_in_the_list(client):
    document_id = upload_photo(client, make_photo()).json()["id"]

    document = client.get(f"/api/documents/{document_id}").json()
    documents = client.get("/api/documents").json()

    assert "Text de test" in document["extractedText"]
    assert "extractedText" not in documents[-1]


def fail_to_read(image):
    raise ai.AIError("AI is down")


@pytest.mark.parametrize(
    "content, read_image, expected_status",
    [
        (b"nu e o poza", None, 422),
        (make_photo(), lambda image: "", 422),
        (make_photo(), fail_to_read, 503),
    ],
)
def test_photo_that_cannot_be_read_is_not_saved(
    client, tmp_path, monkeypatch, content, read_image, expected_status
):
    if read_image is not None:
        monkeypatch.setattr(ai, "read_image", read_image)

    response = upload_photo(client, content)

    assert response.status_code == expected_status
    assert list(tmp_path.iterdir()) == []
    assert len(client.get("/api/documents").json()) == 2
