import pytest

from app.services import storage

def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_documents(client):
    response = client.get("/api/documents")
    assert response.status_code == 200
    documents = response.json()
    assert len(documents) == 2
    assert documents[0] == {
        "id": 1,
        "title": "Introducere in inteligenta artificiala",
        "fileType": "pdf",
        "status": "pending",
        "originalFilename": None,
        "sizeBytes": None,
    }


def test_get_document(client):
    response = client.get("/api/documents/2")
    assert response.status_code == 200
    document = response.json()
    assert document["id"] == 2
    assert document["title"] == "Notiuni de biologie"
    assert document["fileType"] == "txt"
    assert document["status"] == "pending"
    assert "uploadDate" in document


def test_document_not_found(client):
    response = client.get("/api/documents/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found"}


def test_document_id_must_be_a_number(client):
    response = client.get("/api/documents/abc")
    assert response.status_code == 422


def test_values_refused_by_the_database_are_rejected(client):
    assert client.get("/api/documents/99999999999999999999").status_code == 422


def test_title_with_nul_character_is_rejected(client):
    response = client.patch("/api/documents/1", json={"title": "curs\x00"})
    assert response.status_code == 422


def test_delete_document(client):
    response = client.delete("/api/documents/1")
    assert response.status_code == 200
    assert response.json() == {"message": "Document deleted successfully"}

    assert client.get("/api/documents/1").status_code == 404
    assert len(client.get("/api/documents").json()) == 1


def test_delete_missing_document(client):
    response = client.delete("/api/documents/99")
    assert response.status_code == 404

def test_update_document_title(client):
    response = client.patch("/api/documents/1", json={"title": "Inteligenta artificiala - curs 1"})
    assert response.status_code == 200
    document = response.json()
    assert document["title"] == "Inteligenta artificiala - curs 1"
    assert document["fileType"] == "pdf"

    assert client.get("/api/documents/1").json()["title"] == "Inteligenta artificiala - curs 1"


def test_update_document_rejects_empty_title(client):
    response = client.patch("/api/documents/1", json={"title": ""})
    assert response.status_code == 422


def test_update_missing_document(client):
    response = client.patch("/api/documents/99", json={"title": "Nu exista"})
    assert response.status_code == 404

def test_cors_allows_frontend(client):
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_blocks_unknown_site(client):
    response = client.get("/health", headers={"Origin": "http://site-necunoscut.com"})
    assert "access-control-allow-origin" not in response.headers

def test_upload_document(client, tmp_path):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs de test"},
        files={"file": ("curs.txt", b"Continutul cursului", "text/plain")},
    )
    assert response.status_code == 201
    assert response.json() == {"message": "Document uploaded successfully", "id": 3}

    document = client.get("/api/documents/3").json()
    assert document["title"] == "Curs de test"
    assert document["fileType"] == "txt"
    assert document["originalFilename"] == "curs.txt"
    assert document["sizeBytes"] == len(b"Continutul cursului")

    saved_files = list(tmp_path.iterdir())
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == b"Continutul cursului"


def test_upload_rejects_unknown_file_type(client):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Poza"},
        files={"file": ("program.exe", b"nu e un curs", "application/octet-stream")},
    )
    assert response.status_code == 422


def test_upload_rejects_empty_file(client):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Gol"},
        files={"file": ("gol.txt", b"", "text/plain")},
    )
    assert response.status_code == 422


def test_upload_rejects_too_large_file(client, monkeypatch):
    monkeypatch.setattr(storage, "MAX_FILE_SIZE", 10)
    response = client.post(
        "/api/documents/upload",
        data={"title": "Prea mare"},
        files={"file": ("mare.txt", b"mai mult de zece bytes", "text/plain")},
    )
    assert response.status_code == 413


def test_upload_requires_title(client):
    response = client.post(
        "/api/documents/upload",
        data={"title": ""},
        files={"file": ("curs.txt", b"Continut", "text/plain")},
    )
    assert response.status_code == 422

def upload_test_file(client, filename="curs.txt", content=b"Continutul cursului"):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs de test"},
        files={"file": (filename, content, "text/plain")},
    )
    return response.json()["id"]


def test_download_document_file(client):
    document_id = upload_test_file(client)

    response = client.get(f"/api/documents/{document_id}/file")
    assert response.status_code == 200
    assert response.content == b"Continutul cursului"
    assert 'filename="curs.txt"' in response.headers["content-disposition"]


def test_download_document_without_file(client):
    response = client.get("/api/documents/1/file")
    assert response.status_code == 404


def test_download_missing_document(client):
    response = client.get("/api/documents/99/file")
    assert response.status_code == 404


def test_delete_document_removes_file(client, tmp_path):
    document_id = upload_test_file(client)
    assert len(list(tmp_path.iterdir())) == 1

    response = client.delete(f"/api/documents/{document_id}")
    assert response.status_code == 200
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "filename, content",
    [("stricat.pdf", b"nu e pdf"), ("stricat.docx", b"nu e docx"), ("gol.txt", b"   ")],
)
def test_upload_rejects_files_without_readable_text(client, tmp_path, filename, content):
    response = client.post(
        "/api/documents/upload",
        data={"title": "Curs"},
        files={"file": (filename, content)},
    )

    assert response.status_code == 422
    assert list(tmp_path.iterdir()) == []
    assert len(client.get("/api/documents").json()) == 2


def test_upload_shortens_very_long_filename(client):
    document_id = upload_test_file(client, filename="a" * 300 + ".txt")

    document = client.get(f"/api/documents/{document_id}").json()
    assert len(document["originalFilename"]) == 255
    assert document["originalFilename"].endswith(".txt")


def test_title_with_only_spaces_is_rejected(client):
    upload = client.post(
        "/api/documents/upload",
        data={"title": "   "},
        files={"file": ("curs.txt", b"Continut")},
    )
    update = client.patch("/api/documents/1", json={"title": "   "})

    assert upload.status_code == 422
    assert update.status_code == 422
