"""Apply database migrations without stamping an unverified existing schema."""
import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

from app.core.config import BACKEND_DIR, settings
from app.core.database import Base, engine
from app.models import RegistrationLock  # noqa: F401


def _validate_initial_schema(tables: set[str]) -> None:
    inspector = inspect(engine)
    missing = []
    for table_name, table in Base.metadata.tables.items():
        if table_name == "registration_locks":
            continue
        if table_name not in tables:
            missing.append(f"table {table_name}")
            continue
        actual_columns = {column["name"] for column in inspector.get_columns(table_name)}
        missing.extend(
            f"column {table_name}.{column.name}"
            for column in table.columns
            if column.name not in actual_columns
        )
    if missing:
        details = ", ".join(missing)
        raise RuntimeError(
            "Found an existing unversioned database that does not match the initial schema; "
            f"no migration was recorded or applied. Missing: {details}"
        )


def migrate(production: bool = False) -> None:
    if (production or settings.is_production) and engine.dialect.name == "sqlite":
        raise RuntimeError("Refusing a production migration against SQLite; configure the Render DATABASE_URL")

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    tables = set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()

    existing_tables = tables - {"alembic_version"}
    if current is None and existing_tables:
        _validate_initial_schema(existing_tables)
        command.stamp(config, "0001")
        print("Verified existing schema; recorded baseline 0001 without changing its data.")

    command.upgrade(config, "head")
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    head = ScriptDirectory.from_config(config).get_current_head()
    if current != head:
        raise RuntimeError(f"Database migration stopped at {current!r}; expected {head!r}")
    print(f"Database migrations are current ({head}).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--production",
        action="store_true",
        help="refuse to run if DATABASE_URL resolves to SQLite",
    )
    args = parser.parse_args()
    migrate(production=args.production)


if __name__ == "__main__":
    main()
