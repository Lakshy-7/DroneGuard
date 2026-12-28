"""Create or upgrade the database schema with Alembic."""
import sys
from pathlib import Path

backend = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(backend))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import inspect  # noqa: E402

from app.core.database import engine  # noqa: E402

config = Config(str(backend / "alembic.ini"))
config.set_main_option("script_location", str(backend / "migrations"))
tables = inspect(engine).get_table_names()
if "users" in tables and "alembic_version" not in tables:
    command.stamp(config, "head")  # schema was created by the app or the seed script
else:
    command.upgrade(config, "head")
print("Database is up to date")
