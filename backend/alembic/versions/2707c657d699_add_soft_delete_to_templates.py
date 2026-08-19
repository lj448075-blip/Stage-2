"""add_soft_delete_to_templates

Revision ID: 2707c657d699
Revises: a1b2c3d4e5f6
Create Date: 2026-06-22 11:34:39.138005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2707c657d699'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. 先添加为 nullable，避免已有行报 NOT NULL 约束
    op.add_column('templates', sa.Column('is_deleted', sa.Boolean(), nullable=True))
    op.add_column('templates', sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    # 2. 将已有行的 is_deleted 设为 False
    op.execute("UPDATE templates SET is_deleted = FALSE WHERE is_deleted IS NULL")
    # 3. 设为 NOT NULL，并添加 server_default
    op.alter_column('templates', 'is_deleted',
                    existing_type=sa.Boolean(),
                    nullable=False,
                    server_default=sa.text('FALSE'))


def downgrade() -> None:
    op.drop_column('templates', 'deleted_at')
    op.drop_column('templates', 'is_deleted')
