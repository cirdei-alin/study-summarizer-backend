import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
IMAGE_TYPES = {"jpg", "jpeg", "png", "webp", "heic", "heif"}
ALLOWED_FILE_TYPES = {"pdf", "docx", "txt"} | IMAGE_TYPES
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def get_file_type(filename: str) -> str:
    file_type = Path(filename).suffix.lower().lstrip(".")
    if file_type not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=422, detail="Only PDF, DOCX, TXT files and photos are allowed"
        )
    return file_type


def read_file(file: UploadFile) -> bytes:
    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) == 0:
        raise HTTPException(status_code=422, detail="The file is empty")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="The file is larger than 10 MB")

    return content


def save_file(content: bytes, file_type: str) -> str:
    stored_name = f"{uuid.uuid4().hex}.{file_type}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / stored_name).write_bytes(content)

    return stored_name


def get_file_path(stored_name: str) -> Path:
    return UPLOAD_DIR / stored_name


def delete_file(stored_name: str) -> None:
    get_file_path(stored_name).unlink(missing_ok=True)
