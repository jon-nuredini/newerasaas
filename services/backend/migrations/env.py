"""Run only through the separate migration process with migration credentials."""
import os

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

if context.is_offline_mode():
    raise RuntimeError("Offline migrations cannot validate privileges or locking")

engine = create_engine(os.environ["S02_MIGRATION_DSN"], poolclass=NullPool, hide_parameters=True)
try:
    with engine.begin() as connection:
        identity = connection.execute(text("SELECT current_user")).scalar_one()
        if identity != "s02_migrator":
            raise RuntimeError("Migration role required")
        connection.execute(text("SELECT pg_advisory_xact_lock(73105202)"))
        context.configure(connection=connection, version_table_schema="s02",
                          transactional_ddl=True, transaction_per_migration=False)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
