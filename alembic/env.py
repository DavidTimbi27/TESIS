"""Entorno Alembic conectado a los modelos SQLAlchemy del gateway."""

from __future__ import annotations
import os
from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool
from gateway.base_datos import Base
import models  # noqa: F401 - registra todos los metadatos para Alembic.

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
config.set_main_option("sqlalchemy.url", os.getenv("DATABASE_URL", config.get_main_option("sqlalchemy.url")))
target_metadata = Base.metadata


def ejecutar_migraciones_offline() -> None:
    """Genera SQL de migración sin abrir conexión a PostgreSQL."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def ejecutar_migraciones_online() -> None:
    """Aplica revisiones usando una conexión síncrona SQLAlchemy."""
    seccion = config.get_section(config.config_ini_section) or {}
    motor = engine_from_config(seccion, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    motor.dispose()


if context.is_offline_mode():
    ejecutar_migraciones_offline()
else:
    ejecutar_migraciones_online()
