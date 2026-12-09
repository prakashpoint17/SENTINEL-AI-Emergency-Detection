"""Outbound notification delivery log.

Revision ID: 0003_notification_log
Revises: 0002_incidents
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_notification_log"
down_revision: str | None = "0002_incidents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.String(length=36), nullable=True),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("detail", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="SET NULL"),
    )
    op.create_index(
        "ix_notification_log_incident_id", "notification_log", ["incident_id"], unique=False
    )
    op.create_index("ix_notification_log_channel", "notification_log", ["channel"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notification_log_channel", table_name="notification_log")
    op.drop_index("ix_notification_log_incident_id", table_name="notification_log")
    op.drop_table("notification_log")
