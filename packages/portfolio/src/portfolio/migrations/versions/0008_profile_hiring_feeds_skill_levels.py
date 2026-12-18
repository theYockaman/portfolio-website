"""profile hiring fields, skill levels, feed cache

Adds columns with defaults (existing rows get empty values) and a new table; no data is rewritten.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-18 14:51:35.189049
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply this migration."""
    op.create_table('site_feed_cache',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('platform', sa.Text(), nullable=False),
    sa.Column('items', sa.JSON(), nullable=False),
    sa.Column('fetched_at', sa.Text(), nullable=True),
    sa.Column('error', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source'),
    sqlite_autoincrement=True
    )
    with op.batch_alter_table('site_profile', schema=None) as batch_op:
        batch_op.add_column(sa.Column('open_to_work', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('open_roles', sa.JSON(), nullable=False, server_default='[]'))
        batch_op.add_column(sa.Column('work_modes', sa.JSON(), nullable=False, server_default='[]'))
        batch_op.add_column(sa.Column('scheduling_url', sa.Text(), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('focus', sa.Text(), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('interests', sa.JSON(), nullable=False, server_default='[]'))

    with op.batch_alter_table('site_skill_groups', schema=None) as batch_op:
        batch_op.add_column(sa.Column('levels', sa.JSON(), nullable=False, server_default='{}'))



def downgrade() -> None:
    """Undo this migration."""
    with op.batch_alter_table('site_skill_groups', schema=None) as batch_op:
        batch_op.drop_column('levels')

    with op.batch_alter_table('site_profile', schema=None) as batch_op:
        batch_op.drop_column('interests')
        batch_op.drop_column('focus')
        batch_op.drop_column('scheduling_url')
        batch_op.drop_column('work_modes')
        batch_op.drop_column('open_roles')
        batch_op.drop_column('open_to_work')

    op.drop_table('site_feed_cache')
