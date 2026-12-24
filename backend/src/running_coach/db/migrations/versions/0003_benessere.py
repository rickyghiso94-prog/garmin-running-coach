"""benessere giornaliero

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-24 19:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

FLOAT_COLUMNS = [
    "resting_hr", "hrv_night_ms", "hrv_weekly_ms", "hrv_baseline_low_ms", "hrv_baseline_high_ms",
    "sleep_s", "sleep_deep_s", "sleep_rem_s", "sleep_awake_s", "sleep_score", "sleep_need_s", "sleep_avg_hr",
    "sleep_avg_stress", "body_battery_max", "body_battery_min", "body_battery_charged", "stress_avg",
    "respiration_avg", "vo2max",
]


def upgrade() -> None:
    op.create_table(
        'daily_wellness',
        sa.Column('day', sa.Date(), nullable=False),
        *[sa.Column(name, sa.Float(), nullable=True) for name in FLOAT_COLUMNS],
        sa.Column('hrv_status', sa.String(length=30), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('day'),
    )


def downgrade() -> None:
    op.drop_table('daily_wellness')
