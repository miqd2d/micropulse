"""Initial migration

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def create_enum_if_not_exists(name: str, values: list[str]) -> None:
    """Safely create a PostgreSQL ENUM type only if it doesn't already exist."""
    values_sql = ", ".join(f"'{v}'" for v in values)
    op.execute(text(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = '{name}') THEN
                CREATE TYPE {name} AS ENUM ({values_sql});
            END IF;
        END
        $$;
    """))


def upgrade():
    # ── Safely create all ENUM types ─────────────────────────────────────────
    create_enum_if_not_exists("servicetype",     ["python", "nodejs", "docker", "other"])
    create_enum_if_not_exists("environment",     ["development", "staging", "production"])
    create_enum_if_not_exists("heartbeatstatus", ["healthy", "degraded", "unhealthy"])
    create_enum_if_not_exists("alerttype",       ["service_down", "high_cpu", "high_memory", "high_response_time", "chaos_started", "chaos_completed"])
    create_enum_if_not_exists("chaosstatus",     ["pending", "running", "completed", "failed", "cancelled"])
    create_enum_if_not_exists("chaostype",       ["pod_kill", "network_latency", "cpu_memory_stress", "dependency_failure"])

    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id",              sa.String(),  primary_key=True, nullable=False),
        sa.Column("email",           sa.String(),  nullable=False),
        sa.Column("hashed_password", sa.String(),  nullable=False),
        sa.Column("full_name",       sa.String(),  nullable=False),
        sa.Column("is_active",       sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at",      sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # ── services ──────────────────────────────────────────────────────────────
    op.create_table(
        "services",
        sa.Column("id",                      sa.String(),  primary_key=True, nullable=False),
        sa.Column("user_id",                 sa.String(),  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name",                    sa.String(),  nullable=False),
        sa.Column("description",             sa.String(),  nullable=True),
        sa.Column("service_type",            sa.Text(),    nullable=False, server_default="python"),
        sa.Column("api_key",                 sa.String(),  nullable=False),
        sa.Column("environment",             sa.Text(),    nullable=False, server_default="development"),
        sa.Column("is_active",               sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("alert_email",             sa.String(),  nullable=True),
        sa.Column("alert_slack_webhook",     sa.String(),  nullable=True),
        sa.Column("cpu_threshold",           sa.Float(),   nullable=False, server_default="80.0"),
        sa.Column("memory_threshold",        sa.Float(),   nullable=False, server_default="80.0"),
        sa.Column("response_time_threshold", sa.Float(),   nullable=False, server_default="2000.0"),
        sa.Column("updated_at",              sa.DateTime(), nullable=True),
        sa.Column("last_seen",               sa.DateTime(), nullable=True),
        sa.Column("created_at",              sa.DateTime(), nullable=False),
    )
    op.create_index("ix_services_api_key", "services", ["api_key"], unique=True)

    # ── heartbeats ────────────────────────────────────────────────────────────
    op.create_table(
        "heartbeats",
        sa.Column("id",               sa.String(),  primary_key=True, nullable=False),
        sa.Column("service_id",       sa.String(),  sa.ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timestamp",        sa.DateTime(), nullable=False),
        sa.Column("status",           sa.Text(),    nullable=False, server_default="healthy"),
        sa.Column("cpu_percent",      sa.Float(),   nullable=True),
        sa.Column("memory_percent",   sa.Float(),   nullable=True),
        sa.Column("memory_used_mb",   sa.Float(),   nullable=True),
        sa.Column("response_time_ms", sa.Float(),   nullable=True),
        sa.Column("uptime_seconds",   sa.Float(),   nullable=True),
        sa.Column("hostname",         sa.String(),  nullable=True),
        sa.Column("ip_address",       sa.String(),  nullable=True),
        sa.Column("custom_metadata",  sa.JSON(),    nullable=True),
    )
    op.create_index("ix_heartbeats_timestamp",         "heartbeats", ["timestamp"])
    op.create_index("ix_heartbeats_service_timestamp", "heartbeats", ["service_id", "timestamp"])

    # ── alerts ────────────────────────────────────────────────────────────────
    op.create_table(
        "alerts",
        sa.Column("id",          sa.String(),  primary_key=True, nullable=False),
        sa.Column("service_id",  sa.String(),  sa.ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alert_type",  sa.Text(),    nullable=False),
        sa.Column("message",     sa.Text(),    nullable=False),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at",  sa.DateTime(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
    )

    # ── chaos_events ──────────────────────────────────────────────────────────
    op.create_table(
        "chaos_events",
        sa.Column("id",               sa.String(),   primary_key=True, nullable=False),
        sa.Column("service_id",       sa.String(),   sa.ForeignKey("services.id", ondelete="CASCADE"), nullable=False),
        sa.Column("initiated_by",     sa.String(),   sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("chaos_type",       sa.Text(),     nullable=False),
        sa.Column("status",           sa.Text(),     nullable=False, server_default="pending"),
        sa.Column("config",           sa.JSON(),     nullable=True),
        sa.Column("started_at",       sa.DateTime(), nullable=False),
        sa.Column("completed_at",     sa.DateTime(), nullable=True),
        sa.Column("duration_seconds", sa.Integer(),  nullable=True),
        sa.Column("result_summary",   sa.Text(),     nullable=True),
    )


def downgrade():
    op.drop_table("chaos_events")
    op.drop_table("alerts")
    op.drop_table("heartbeats")
    op.drop_table("services")
    op.drop_table("users")
    op.execute(text("DROP TYPE IF EXISTS chaostype"))
    op.execute(text("DROP TYPE IF EXISTS chaosstatus"))
    op.execute(text("DROP TYPE IF EXISTS alerttype"))
    op.execute(text("DROP TYPE IF EXISTS heartbeatstatus"))
    op.execute(text("DROP TYPE IF EXISTS environment"))
    op.execute(text("DROP TYPE IF EXISTS servicetype"))
