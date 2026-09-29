"""Configuración común de pruebas de integración sobre PostgreSQL dedicado."""

from __future__ import annotations
import os
import pytest
from alembic import command
from alembic.config import Config

_url_pruebas = os.getenv("TEST_DATABASE_URL")
if not _url_pruebas:
    raise RuntimeError("Define TEST_DATABASE_URL con credenciales de una base PostgreSQL dedicada *_test")
os.environ["DATABASE_URL"] = _url_pruebas
os.environ.setdefault("JWT_SECRET", "pruebas-locales-secreto-aleatorio-mayor-a-32-bytes")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("APP_ENV", "test")

from gateway.base_datos import Base, engine, SessionLocal  # noqa: E402
import models  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def esquema_postgresql():
    """Asegura que la suite no borre ni use una base SQLite o productiva."""
    if engine.dialect.name != "postgresql":
        pytest.fail("La suite de integración debe usar PostgreSQL mediante TEST_DATABASE_URL")
    if not engine.url.database or not engine.url.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL debe apuntar a una base cuyo nombre termine en _test")
    with engine.begin() as conexion:
        conexion.exec_driver_sql("DROP TABLE IF EXISTS alembic_version CASCADE")
    Base.metadata.drop_all(engine)
    command.upgrade(Config("alembic.ini"), "head")
    sesion = SessionLocal()
    try:
        for nombre, descripcion in (("admin", "Administración"), ("operador", "Operación"), ("consulta", "Consulta")):
            if sesion.query(models.Rol).filter_by(nombre=nombre).one_or_none() is None:
                sesion.add(models.Rol(nombre=nombre, descripcion=descripcion))
        sesion.commit()
    finally:
        sesion.close()
    yield
    Base.metadata.drop_all(engine)
    with engine.begin() as conexion:
        conexion.exec_driver_sql("DROP TABLE IF EXISTS alembic_version CASCADE")
