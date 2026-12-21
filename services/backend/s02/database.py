"""Request-scoped PostgreSQL transactions and fail-closed pool reset."""
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import DBAPIError
from psycopg.pq import TransactionStatus


def clean_connection(connection):
    connection.rollback()
    if connection.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("Connection is not idle")
    previous = connection.autocommit
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("DISCARD ALL", prepare=False)
            cursor.execute(
                "SELECT current_user = session_user, "
                "nullif(current_setting('app.actor_id', true), '') IS NULL, "
                "nullif(current_setting('app.organization_id', true), '') IS NULL",
                prepare=False,
            )
            if cursor.fetchone() != (True, True, True):
                raise RuntimeError("Connection reset verification failed")
    finally:
        connection.autocommit = previous


def create_application_engine(dsn, **options):
    engine = create_engine(
        dsn, connect_args={"prepare_threshold": None}, pool_reset_on_return=None,
        hide_parameters=True, isolation_level="READ COMMITTED", **options,
    )

    @event.listens_for(engine, "reset")
    def reset(connection, record, state):
        if not state.terminate_only:
            try:
                clean_connection(connection)
            except BaseException:
                record.invalidate()
                raise

    @event.listens_for(engine, "checkout")
    def checkout(connection, record, proxy):
        try:
            clean_connection(connection)
        except BaseException:
            record.invalidate()
            raise

    return engine


def set_context(connection, actor=None, organization=None):
    connection.execute(
        text("SELECT set_config('app.actor_id', :actor, true), "
             "set_config('app.organization_id', :organization, true)"),
        {"actor": str(actor) if actor else "", "organization": str(organization) if organization else ""},
    )


@contextmanager
def request_transaction(engine, *, read_only=False):
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            if read_only:
                # Must be the first statement in the transaction. This provides
                # a database-enforced backstop for model-invoked read tools.
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            set_context(connection)
            yield connection
            transaction.commit()
        except BaseException as error:
            if (not isinstance(error, Exception)
                    or isinstance(error, DBAPIError) and
                    (error.connection_invalidated or getattr(error.orig, "sqlstate", None) == "57014")):
                connection.invalidate()
            try:
                transaction.rollback()
            except BaseException:
                connection.invalidate()
            if connection.invalidated:
                connection.invalidate()
            raise
