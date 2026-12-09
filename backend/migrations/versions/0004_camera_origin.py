"""Camera origin marker: physical vs simulated.

A simulated camera is a normal camera row whose source is an FFmpeg publisher
feeding MediaMTX.  The `origin` column only exists so the UI can label it: it
changes no ingestion, detection or evidence behaviour.

Revision ID: 0004_camera_origin
Revises: 0003_notification_log
Create Date: 2026-12-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_camera_origin"
down_revision: str | None = "0003_notification_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "cameras",
        sa.Column("origin", sa.String(length=16), nullable=False, server_default="physical"),
    )


def downgrade() -> None:
    op.drop_column("cameras", "origin")
