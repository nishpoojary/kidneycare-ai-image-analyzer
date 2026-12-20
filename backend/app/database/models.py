from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    full_name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )


class ScanRecord(Base):
    __tablename__ = "scan_records"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False
    )
    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    original_image_path: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    prediction: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False
    )
    class_probabilities: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )
    gradcam_layer: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    gradcam_overlay_path: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    heatmap_path: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    highlighted_region_path: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    explanation: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    rag_information: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )
    report_path: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )


class OCRRecord(Base):
    __tablename__ = "ocr_records"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False
    )
    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    file_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )
    file_path: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    total_pages: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    extraction_method: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    extracted_text: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    pages: Mapped[list] = mapped_column(
        JSON, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )