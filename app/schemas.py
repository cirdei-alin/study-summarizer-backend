from datetime import datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DocumentListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    file_type: str = Field(serialization_alias="fileType")
    status: str
    original_filename: str | None = Field(serialization_alias="originalFilename")
    size_bytes: int | None = Field(serialization_alias="sizeBytes")


class DocumentDetail(DocumentListItem):
    upload_date: datetime = Field(serialization_alias="uploadDate")
    summary: str | None
    summary_type: str | None = Field(serialization_alias="summaryType")
    summarized_at: datetime | None = Field(serialization_alias="summarizedAt")

class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    file_type: Literal["pdf", "docx", "txt"] | None = Field(
        default=None, validation_alias="fileType"
    )

class SummaryRequest(BaseModel):
    summary_type: str = Field(default="concise", validation_alias="summaryType")
