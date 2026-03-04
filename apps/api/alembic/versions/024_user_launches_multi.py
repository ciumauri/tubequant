"""user_launches: múltiplos lançamentos por usuário (id, nome, etc).

Revision ID: 024_user_launches
Revises: 023_video_ideas
Create Date: 2026-02-26

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '024_user_launches'
down_revision: Union[str, None] = '023_video_ideas'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Criar tabela user_launches
    op.create_table(
        'user_launches',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(200), nullable=False, server_default='Meu lançamento'),
        sa.Column('niche_id', sa.BigInteger(), nullable=True),
        sa.Column('subniche_id', sa.BigInteger(), nullable=True),
        sa.Column('content_plan_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['niche_id'], ['niches.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subniche_id'], ['subniches.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['content_plan_id'], ['content_plans.id'], ondelete='SET NULL'),
    )
    op.create_index('ix_user_launches_user_id', 'user_launches', ['user_id'], unique=False)
    op.create_index('ix_user_launches_content_plan_id', 'user_launches', ['content_plan_id'], unique=False)

    # 2. Migrar: criar um launch por usuário a partir de user_launch_state
    conn.execute(sa.text("""
        INSERT INTO user_launches (id, user_id, name, niche_id, subniche_id, content_plan_id, created_at, updated_at)
        SELECT gen_random_uuid(), user_id, 'Meu lançamento', niche_id, subniche_id, content_plan_id,
               COALESCE(updated_at, now()), COALESCE(updated_at, now())
        FROM user_launch_state
    """))

    # 3. Criar launches para usuários com progresso mas sem state
    conn.execute(sa.text("""
        INSERT INTO user_launches (id, user_id, name, created_at, updated_at)
        SELECT gen_random_uuid(), up.user_id, 'Meu lançamento', now(), now()
        FROM (SELECT DISTINCT user_id FROM user_launch_progress) up
        WHERE NOT EXISTS (SELECT 1 FROM user_launches ul WHERE ul.user_id = up.user_id)
    """))

    # 4. Adicionar active_launch_id em user_launch_state
    op.add_column('user_launch_state', sa.Column('active_launch_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        'fk_user_launch_state_active_launch',
        'user_launch_state',
        'user_launches',
        ['active_launch_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_index('ix_user_launch_state_active_launch_id', 'user_launch_state', ['active_launch_id'], unique=False)

    # 5. Inserir state para usuários com launch mas sem state
    conn.execute(sa.text("""
        INSERT INTO user_launch_state (user_id, active_launch_id, current_day, updated_at)
        SELECT ul.user_id, ul.id, 1, now()
        FROM user_launches ul
        WHERE NOT EXISTS (SELECT 1 FROM user_launch_state uls WHERE uls.user_id = ul.user_id)
    """))

    # 6. Atualizar active_launch_id
    conn.execute(sa.text("""
        UPDATE user_launch_state uls
        SET active_launch_id = (
            SELECT ul.id FROM user_launches ul
            WHERE ul.user_id = uls.user_id
            ORDER BY ul.created_at ASC
            LIMIT 1
        )
    """))

    # 7. Adicionar launch_id em user_launch_progress
    op.add_column('user_launch_progress', sa.Column('launch_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        'fk_user_launch_progress_launch',
        'user_launch_progress',
        'user_launches',
        ['launch_id'],
        ['id'],
        ondelete='CASCADE',
    )
    op.create_index('ix_user_launch_progress_launch_id', 'user_launch_progress', ['launch_id'], unique=False)

    # 8. Migrar progress: associar ao launch ativo
    conn.execute(sa.text("""
        UPDATE user_launch_progress ulp
        SET launch_id = (
            SELECT uls.active_launch_id FROM user_launch_state uls
            WHERE uls.user_id = ulp.user_id
        )
    """))
    conn.execute(sa.text("""
        UPDATE user_launch_progress ulp
        SET launch_id = (
            SELECT ul.id FROM user_launches ul
            WHERE ul.user_id = ulp.user_id
            ORDER BY ul.created_at ASC
            LIMIT 1
        )
        WHERE ulp.launch_id IS NULL
    """))

    # 9. Trocar PK de user_launch_progress
    op.drop_constraint('user_launch_progress_pkey', 'user_launch_progress', type_='primary')
    op.alter_column('user_launch_progress', 'launch_id', nullable=False)
    op.create_primary_key('user_launch_progress_pkey', 'user_launch_progress', ['launch_id', 'task_id'])
    op.drop_column('user_launch_progress', 'user_id')


def downgrade() -> None:
    op.drop_constraint('user_launch_progress_pkey', 'user_launch_progress', type_='primary')
    op.add_column('user_launch_progress', sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=True))
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE user_launch_progress ulp
        SET user_id = (SELECT user_id FROM user_launches WHERE id = ulp.launch_id)
    """))
    op.alter_column('user_launch_progress', 'user_id', nullable=False)
    op.create_primary_key('user_launch_progress_pkey', 'user_launch_progress', ['user_id', 'task_id'])
    op.drop_constraint('fk_user_launch_progress_launch', 'user_launch_progress', type_='foreignkey')
    op.drop_index('ix_user_launch_progress_launch_id', table_name='user_launch_progress')
    op.drop_column('user_launch_progress', 'launch_id')

    op.drop_constraint('fk_user_launch_state_active_launch', 'user_launch_state', type_='foreignkey')
    op.drop_index('ix_user_launch_state_active_launch_id', table_name='user_launch_state')
    op.drop_column('user_launch_state', 'active_launch_id')

    op.drop_index('ix_user_launches_content_plan_id', table_name='user_launches')
    op.drop_index('ix_user_launches_user_id', table_name='user_launches')
    op.drop_table('user_launches')
