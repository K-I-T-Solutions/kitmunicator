"""Basisschema: Stand vor Migration 0001

Bisher entstanden die Grundtabellen nur durch create_all (DEBUG=true),
eine leere Datenbank ließ sich deshalb nicht migrieren.

Bildet bewusst den alten Stand ab, nicht die heutigen Models – 0001 bis 0008
bauen darauf auf. Datenbanken ab Stand 0001 sind nicht betroffen.

Revision ID: 0000
Revises:
Create Date: 2026-12-01

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0000"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ENUMS = ("calldirection", "callstatus", "presencestatus")


def _id() -> sa.Column:
    return sa.Column("id", sa.Integer, primary_key=True)


def _timestamp(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def _account_fk() -> sa.Column:
    return sa.Column("sip_account_id", sa.Integer, sa.ForeignKey("sip_accounts.id"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "sip_accounts",
        _id(),
        sa.Column("user_id", sa.String(255), nullable=False),
        sa.Column("username", sa.String(100), nullable=False, unique=True),
        sa.Column("extension", sa.String(20), nullable=False, unique=True),
        # 0002 benennt die Spalte in password_encrypted um
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
    )
    op.create_index("ix_sip_accounts_user_id", "sip_accounts", ["user_id"], unique=True)

    op.create_table(
        "call_records",
        _id(),
        _account_fk(),
        sa.Column("asterisk_unique_id", sa.String(100), nullable=False, unique=True),
        sa.Column("caller_number", sa.String(50), nullable=False),
        sa.Column("callee_number", sa.String(50), nullable=False),
        sa.Column("direction", sa.Enum("inbound", "outbound", "internal", name="calldirection"), nullable=False),
        sa.Column("status", sa.Enum("answered", "no_answer", "busy", "failed", name="callstatus"), nullable=False),
        sa.Column("duration_seconds", sa.Integer, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        _timestamp("created_at"),
    )
    op.create_index("ix_call_records_sip_account_id", "call_records", ["sip_account_id"])

    op.create_table(
        "voicemails",
        _id(),
        _account_fk(),
        sa.Column("caller_number", sa.String(50), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("duration_seconds", sa.Integer, nullable=False),
        sa.Column("is_read", sa.Boolean, nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        _timestamp("created_at"),
    )
    op.create_index("ix_voicemails_sip_account_id", "voicemails", ["sip_account_id"])

    op.create_table(
        "user_presence",
        sa.Column("user_id", sa.String(255), primary_key=True),
        sa.Column("status", sa.Enum("available", "busy", "away", "dnd", name="presencestatus"), nullable=False),
        _timestamp("updated_at"),
    )


def downgrade() -> None:
    for table in ("user_presence", "voicemails", "call_records", "sip_accounts"):
        op.drop_table(table)
    for name in _ENUMS:
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
