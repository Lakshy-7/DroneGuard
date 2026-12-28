"""Idempotently create and initialize the first-registration lock."""
import sqlalchemy as sa
from alembic import op


def ensure_registration_lock() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("registration_locks"):
        op.create_table(
            "registration_locks",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("registration_closed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.PrimaryKeyConstraint("id"),
        )
    else:
        columns = {column["name"] for column in inspector.get_columns("registration_locks")}
        if "id" not in columns:
            raise RuntimeError("Existing registration_locks table is missing its id column")
        if "registration_closed" not in columns:
            op.add_column(
                "registration_locks",
                sa.Column("registration_closed", sa.Boolean(), nullable=False, server_default=sa.false()),
            )

    table = sa.Table("registration_locks", sa.MetaData(), autoload_with=bind)
    dialect = bind.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert

        statement = insert(table).values(id=1, registration_closed=False)
        bind.execute(statement.on_conflict_do_nothing(index_elements=[table.c.id]))
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert

        statement = insert(table).values(id=1, registration_closed=False)
        bind.execute(statement.on_conflict_do_nothing(index_elements=[table.c.id]))
    elif dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert

        statement = insert(table).values(id=1, registration_closed=False)
        bind.execute(statement.on_duplicate_key_update(id=statement.inserted.id))
    else:
        exists = bind.execute(sa.select(table.c.id).where(table.c.id == 1)).first()
        if exists is None:
            bind.execute(sa.insert(table).values(id=1, registration_closed=False))

    users = sa.table("users", sa.column("id", sa.Integer()))
    has_users = sa.exists(sa.select(1).select_from(users))
    bind.execute(
        table.update()
        .where(table.c.id == 1)
        .where(has_users)
        .values(registration_closed=True)
    )
