"""Initial schema: create urls and analytics tables

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-11-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create urls table
    op.create_table(
        'urls',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('short_code', sa.String(length=32), nullable=False),
        sa.Column('long_url', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_urls_short_code'), 'urls', ['short_code'], unique=True)
    op.create_index(op.f('ix_urls_expires_at'), 'urls', ['expires_at'], unique=False)

    # 2. Create analytics table
    op.create_table(
        'analytics',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('event_id', sa.String(length=36), nullable=False),
        sa.Column('short_code', sa.String(length=32), nullable=False),
        sa.Column('clicked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('user_agent', sa.Text(), nullable=True),
        sa.Column('referer', sa.Text(), nullable=True),
        sa.Column('device_category', sa.String(length=32), nullable=True),
        sa.Column('browser_category', sa.String(length=32), nullable=True),
        sa.Column('os_category', sa.String(length=32), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_analytics_event_id'), 'analytics', ['event_id'], unique=True)
    op.create_index(op.f('ix_analytics_short_code'), 'analytics', ['short_code'], unique=False)
    op.create_index(op.f('ix_analytics_clicked_at'), 'analytics', ['clicked_at'], unique=False)
    op.create_index('idx_analytics_code_time', 'analytics', ['short_code', 'clicked_at'], unique=False)


def downgrade() -> None:
    op.drop_index('idx_analytics_code_time', table_name='analytics')
    op.drop_index(op.f('ix_analytics_clicked_at'), table_name='analytics')
    op.drop_index(op.f('ix_analytics_short_code'), table_name='analytics')
    op.drop_index(op.f('ix_analytics_event_id'), table_name='analytics')
    op.drop_table('analytics')

    op.drop_index(op.f('ix_urls_expires_at'), table_name='urls')
    op.drop_index(op.f('ix_urls_short_code'), table_name='urls')
    op.drop_table('urls')
