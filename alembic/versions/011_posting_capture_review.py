"""What the user verified on the employer's page when capturing a posting.

`verified_remote_status` is the work arrangement the user confirmed (a RemoteStatus
value), kept apart from `remote_status`, which is inferred from Adzuna's text.
`capture_note` is a short free-text note from the same moment.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "011_posting_capture_review"
down_revision = "010_unemployment_contacts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {c["name"] for c in inspect(op.get_bind()).get_columns("job_postings")}
    with op.batch_alter_table("job_postings") as batch:
        if "verified_remote_status" not in existing:
            batch.add_column(sa.Column("verified_remote_status", sa.String(30), nullable=True))
        if "capture_note" not in existing:
            batch.add_column(sa.Column("capture_note", sa.String(500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("job_postings") as batch:
        batch.drop_column("capture_note")
        batch.drop_column("verified_remote_status")
