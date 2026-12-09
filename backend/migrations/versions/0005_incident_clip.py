"""Add incident video clip path column.

Revision ID: 0005_incident_clip
Revises: 0004_camera_origin
Create Date: 2026-12-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_incident_clip"
down_revision: str | None = "0004_camera_origin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("incidents", sa.Column("clip_path", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("incidents", "clip_path")
