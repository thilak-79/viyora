from alembic import context
from sqlalchemy import create_engine
from app.config import Settings
from app.db.models import Base

target_metadata = Base.metadata
url = Settings().database_url

if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url)
    with engine.connect() as connection:
        def include_object(obj, name, type_, reflected, compare_to):
            return not (connection.dialect.name == "sqlite" and type_ == "index"
                        and obj.info.get("postgresql_only"))

        context.configure(connection=connection, target_metadata=target_metadata,
                          compare_type=True, include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
