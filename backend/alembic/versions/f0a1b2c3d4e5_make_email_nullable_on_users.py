"""make email nullable on users

Revision ID: f0a1b2c3d4e5
Revises: 9e0a3f2c1b2b
Create Date: 2026-06-20 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f0a1b2c3d4e5'
down_revision: Union[str, None] = '9e0a3f2c1b2b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 删除 email 上的唯一索引
    op.drop_index('ix_users_email', table_name='users')

    # 修改 email 列为 nullable
    op.alter_column('users', 'email',
               existing_type=sa.String(length=255),
               nullable=True)

    # 重新创建唯一索引（PostgreSQL 中 NULL 不违反 UNIQUE 约束，多个 NULL 值是允许的）
    op.create_index('ix_users_email', 'users', ['email'], unique=True)


def downgrade() -> None:
    # 删除当前的唯一索引
    op.drop_index('ix_users_email', table_name='users')

    # 将 email 列改回 NOT NULL（注意：如果数据库中有 NULL 值会失败）
    op.alter_column('users', 'email',
               existing_type=sa.String(length=255),
               nullable=False)

    # 重新创建唯一索引
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
