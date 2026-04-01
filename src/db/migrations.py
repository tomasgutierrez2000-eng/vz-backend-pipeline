"""Helper to run Alembic migrations programmatically."""

from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config


def get_alembic_config() -> Config:
    """Build Alembic config pointing to the project alembic directory."""
    project_root = Path(__file__).parent.parent.parent
    alembic_cfg = Config(str(project_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(project_root / "alembic"))
    db_url = os.environ.get("DATABASE_URL", "sqlite:///./vz_pipeline.db")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    return alembic_cfg


def run_migrations() -> None:
    """Run all pending Alembic migrations."""
    cfg = get_alembic_config()
    command.upgrade(cfg, "head")


def create_migration(message: str) -> None:
    """Auto-generate a new migration."""
    cfg = get_alembic_config()
    command.revision(cfg, autogenerate=True, message=message)


def get_current_revision() -> str | None:
    """Return the current migration revision."""
    from alembic.runtime.migration import MigrationContext
    from src.db.connection import get_engine

    with get_engine().connect() as conn:
        ctx = MigrationContext.configure(conn)
        return ctx.get_current_revision()
