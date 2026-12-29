from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]
CourseText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=1_000_000,
        pattern=r"^[^\x00]*$",  # PostgreSQL nu acceptă caracterul NUL
    ),
]


class SummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    summary_type: str = Field(serialization_alias="summaryType")
    content: str
    created_at: datetime = Field(serialization_alias="createdAt")
    is_outdated: bool = Field(serialization_alias="isOutdated")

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
    extracted_text: str | None = Field(serialization_alias="extractedText")
    summaries: list[SummaryOut]

class DocumentUpdate(BaseModel):
    title: Title | None = None
    extracted_text: CourseText | None = Field(
        default=None, validation_alias="extractedText"
    )

class SummaryRequest(BaseModel):
    summary_type: str = Field(default="concise", validation_alias="summaryType")
