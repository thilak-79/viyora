from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from app.config import Settings

def make_engine(settings: Settings):
    kwargs = {"pool_pre_ping": True, "hide_parameters": True}
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["connect_args"] = {"connect_timeout": 5}
    engine = create_engine(settings.database_url, **kwargs)
    if settings.database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_fks(dbapi_connection, _):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")
    return engine

def make_session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)
