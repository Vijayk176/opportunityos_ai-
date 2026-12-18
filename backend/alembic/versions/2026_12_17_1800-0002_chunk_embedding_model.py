"""document_chunks.embedding_model

Each chunk records which embedding model produced its vector, exactly like opportunities.embedding_model,
so retrieval only compares vectors made by the same model.

Revision ID: 0002_chunk_embedding_model
Revises: 0001_initial_schema
Create Date: 2026-12-17 18:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_chunk_embedding_model"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Adding a NULLable column without a default is a metadata-only change: no table rewrite, instant.
    op.add_column("document_chunks", sa.Column("embedding_model", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("document_chunks", "embedding_model")
