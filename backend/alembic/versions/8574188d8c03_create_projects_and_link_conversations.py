"""create projects and link conversations

Revision ID: 8574188d8c03
Revises: 49ed76dc3216
Create Date: 2026-12-09 20:42:23.330424

"""
import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '8574188d8c03'
down_revision: str | Sequence[str] | None = '49ed76dc3216'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'projects',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column(
            'status',
            sa.String(length=30),
            server_default='planning',
            nullable=False,
        ),
        sa.Column('plan', sa.JSON(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_projects_user_id'),
        'projects',
        ['user_id'],
        unique=False,
    )

    op.add_column(
        'conversations',
        sa.Column('project_id', sa.Uuid(), nullable=True),
    )

    bind = op.get_bind()
    conversations = bind.execute(
        sa.text(
            "SELECT id, user_id, title, created_at, updated_at "
            "FROM conversations"
        )
    ).mappings().all()

    for conversation in conversations:
        project_id = uuid.uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO projects "
                "(id, user_id, title, status, plan, created_at, updated_at) "
                "VALUES "
                "(:id, :user_id, :title, :status, NULL, :created_at, :updated_at)"
            ),
            {
                "id": project_id,
                "user_id": conversation["user_id"],
                "title": conversation["title"] or "Untitled project",
                "status": "planning",
                "created_at": conversation["created_at"],
                "updated_at": conversation["updated_at"],
            },
        )
        bind.execute(
            sa.text(
                "UPDATE conversations "
                "SET project_id = :project_id "
                "WHERE id = :conversation_id"
            ),
            {
                "project_id": project_id,
                "conversation_id": conversation["id"],
            },
        )

    op.alter_column('conversations', 'project_id', nullable=False)
    op.drop_index(op.f('ix_conversations_user_id'), table_name='conversations')
    op.create_unique_constraint(
        'uq_conversations_project_id',
        'conversations',
        ['project_id'],
    )
    op.drop_constraint(
        op.f('conversations_user_id_fkey'),
        'conversations',
        type_='foreignkey',
    )
    op.create_foreign_key(
        'fk_conversations_project_id_projects',
        'conversations',
        'projects',
        ['project_id'],
        ['id'],
        ondelete='CASCADE',
    )
    op.drop_column('conversations', 'user_id')
    op.drop_column('conversations', 'title')


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        'conversations',
        sa.Column('title', sa.String(length=200), nullable=True),
    )
    op.add_column(
        'conversations',
        sa.Column('user_id', sa.Uuid(), nullable=True),
    )

    bind = op.get_bind()
    bind.execute(
        sa.text(
            "UPDATE conversations AS c "
            "SET title = p.title, user_id = p.user_id "
            "FROM projects AS p "
            "WHERE c.project_id = p.id"
        )
    )
    op.alter_column('conversations', 'user_id', nullable=False)

    op.drop_constraint(
        'fk_conversations_project_id_projects',
        'conversations',
        type_='foreignkey',
    )
    op.drop_constraint(
        'uq_conversations_project_id',
        'conversations',
        type_='unique',
    )
    op.create_foreign_key(
        op.f('conversations_user_id_fkey'),
        'conversations',
        'users',
        ['user_id'],
        ['id'],
        ondelete='CASCADE',
    )
    op.create_index(
        op.f('ix_conversations_user_id'),
        'conversations',
        ['user_id'],
        unique=False,
    )
    op.drop_column('conversations', 'project_id')
    op.drop_index(op.f('ix_projects_user_id'), table_name='projects')
    op.drop_table('projects')
