from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.services import generating

class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    upload_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    original_filename: Mapped[str | None] = mapped_column(String(255))
    stored_name: Mapped[str | None] = mapped_column(
        String(64), unique=True, index=True
    )
    size_bytes: Mapped[int | None]
    extracted_text: Mapped[str | None] = mapped_column(Text)
    text_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summaries: Mapped[list["Summary"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="Summary.id",
    )

    @property
    def generating(self) -> list[str]:
        """Tipurile de rezumat care se fac chiar acum pentru acest document."""
        return generating.get_types(self.id)

class Summary(Base):
    __tablename__ = "summaries"
    __table_args__ = (UniqueConstraint("document_id", "summary_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    summary_type: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    document: Mapped["Document"] = relationship(back_populates="summaries")

    @property
    def is_outdated(self) -> bool:
        """Spune dacă textul a fost corectat după ce s-a făcut rezumatul."""
        text_updated_at = self.document.text_updated_at
        return text_updated_at is not None and self.created_at < text_updated_at
