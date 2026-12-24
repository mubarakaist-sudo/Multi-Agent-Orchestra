"""Pydantic schemas for uploaded files and quick notes."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class NoteCreate(BaseModel):
    """Payload for attaching a quick plain-text note."""

    title: str = Field(default="Quick note", min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=30000)

    @field_validator("title", "content")
    @classmethod
    def strip_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace only.")
        return stripped


class UploadResponse(BaseModel):
    """Metadata returned for an uploaded file or note."""

    id: str
    filename: str
    content_type: str
    source_type: Literal["file", "note"] = "file"
    size_bytes: int
    char_count: int
    truncated: bool = False
    created_at: datetime
