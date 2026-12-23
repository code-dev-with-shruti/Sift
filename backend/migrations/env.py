# Alembic entry point. init_db() passes its own connection; the `alembic` command opens one.

from alembic import context

from app.db.schemas import Base, engine


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with engine.begin() as connection:
        run(connection)
