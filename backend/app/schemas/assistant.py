"""Schemas for the document assistant (RAG)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DocumentOut(BaseModel):
    id: int
    original_filename: str
    page_count: int | None
    created_at: datetime


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)

    @field_validator("question")
    @classmethod
    def strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise ValueError("Please type a question.")
        return v


class SourceOut(BaseModel):
    n: int
    document_id: int
    document_name: str
    page_number: int
    excerpt: str
    similarity: float | None
    semantic_rank: int | None
    keyword_rank: int | None


class AnswerOut(BaseModel):
    found: bool
    answer: str
    mode: Literal["extractive", "llm"]
    sources: list[SourceOut]
    retrieval_model: str
    llm_model: str | None
    notes: list[str]


class UploadResult(BaseModel):
    id: int
    page_count: int
    chunk_count: int
