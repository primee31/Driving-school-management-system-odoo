from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()
db_url = settings.normalized_database_url

connect_args = {}
engine_kwargs = {"pool_pre_ping": True, "future": True}

if settings.is_sqlite:
    connect_args["check_same_thread"] = False
    engine = create_engine(db_url, connect_args=connect_args, future=True)

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
elif settings.is_supabase_pooler:
    # Supabase PgBouncer Transaction Pooler (port 6543):
    # - Disable client-side pooling (NullPool)
    # - Disable server-side prepared statements (prepare_threshold=None) for psycopg3
    connect_args["prepare_threshold"] = None
    engine = create_engine(
        db_url,
        connect_args=connect_args,
        poolclass=NullPool,
        future=True,
    )
elif settings.is_postgres:
    engine_kwargs["pool_recycle"] = 1800
    engine = create_engine(db_url, connect_args=connect_args, **engine_kwargs)
else:
    engine_kwargs["pool_recycle"] = 1800
    engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
