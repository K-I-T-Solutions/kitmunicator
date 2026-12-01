"""add fcm_token to sip_accounts

Revision ID: 0001
Revises: 0000
Create Date: 2026-05-08

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = "0000"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sip_accounts",
        sa.Column("fcm_token", sa.String(512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("sip_accounts", "fcm_token")
