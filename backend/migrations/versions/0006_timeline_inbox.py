"""Application timeline (every change to a job's application), a time for next steps, and the inbox reader's messages.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("jobs") as b:
        b.add_column(sa.Column("next_step_time", sa.String(), server_default="", nullable=False))   # "HH:MM" local

    op.create_table(
        "job_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.String(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("old", sa.Text(), server_default="", nullable=False),
        sa.Column("new", sa.Text(), server_default="", nullable=False),
        sa.Column("source", sa.String(), server_default="", nullable=False),
        sa.Column("detail", sa.Text(), server_default="", nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_events_job_id", "job_events", ["job_id"])
    op.create_table(
        "inbox_messages",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("message_id", sa.String(), server_default="", nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.Column("sender", sa.String(), server_default="", nullable=False),
        sa.Column("subject", sa.Text(), server_default="", nullable=False),
        sa.Column("snippet", sa.Text(), server_default="", nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("read_by", sa.String(), server_default="rules", nullable=False),
        sa.Column("job_id", sa.String(), nullable=True),
        sa.Column("candidates", JSONType, nullable=True),
        sa.Column("event_title", sa.Text(), server_default="", nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("event_time", sa.String(), server_default="", nullable=False),
        sa.Column("state", sa.String(), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inbox_messages_state", "inbox_messages", ["state"])
    op.create_index("ix_inbox_messages_job_id", "inbox_messages", ["job_id"])

    # The one step older applications have a date for: when they were sent.
    op.execute("INSERT INTO job_events (job_id, at, kind, old, new, source, detail, updated_at) "
               "SELECT id, applied_at, 'status', 'not_applied', 'applied', '', '', CURRENT_TIMESTAMP FROM jobs "
               "WHERE applied_at IS NOT NULL AND application_status <> 'not_applied'")


def downgrade() -> None:
    op.drop_table("inbox_messages")
    op.drop_table("job_events")
    with op.batch_alter_table("jobs") as b:
        b.drop_column("next_step_time")
