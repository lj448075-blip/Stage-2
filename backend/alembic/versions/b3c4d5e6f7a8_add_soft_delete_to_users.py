"""add soft delete and deactivation fields to users

Revision ID: b3c4d5e6f7a8
Revises: 2707c657d699
Create Date: 2026-06-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3c4d5e6f7a8'
down_revision: Union[str, None] = '2707c657d699'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('deactivated_at', sa.DateTime(timezone=True), nullable=True))
    # 软删除字段
    op.add_column('users', sa.Column('is_deleted', sa.Boolean(), nullable=True))
    op.add_column('users', sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE users SET is_deleted = FALSE WHERE is_deleted IS NULL")
    op.alter_column('users', 'is_deleted',
                    existing_type=sa.Boolean(),
                    nullable=False,
                    server_default=sa.text('FALSE'))


def downgrade() -> None:
    op.drop_column('users', 'deleted_at')
    op.drop_column('users', 'is_deleted')
    op.drop_column('users', 'deactivated_at')
