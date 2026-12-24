"""diario e training override

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-25 10:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'diary_entry',
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('energy', sa.Integer(), nullable=True),
        sa.Column('soreness', sa.Integer(), nullable=True),
        sa.Column('pain_level', sa.Integer(), nullable=True),
        sa.Column('pain_area', sa.String(length=80), nullable=True),
        sa.Column('illness', sa.Boolean(), nullable=True),
        sa.Column('motivation', sa.Integer(), nullable=True),
        sa.Column('sleep_quality', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('day'),
    )
    op.create_table(
        'override_decision',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('planned', sa.JSON(), nullable=False),
        sa.Column('garmin', sa.JSON(), nullable=True),
        sa.Column('evaluation', sa.JSON(), nullable=False),
        sa.Column('choice', sa.String(length=20), nullable=True),
        sa.Column('outcome_notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('override_decision') as batch:
        batch.create_index('ix_override_decision_day', ['day'])


def downgrade() -> None:
    op.drop_table('override_decision')
    op.drop_table('diary_entry')