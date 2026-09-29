"""Configuración de SQLAlchemy para la base PostgreSQL del gateway."""

from __future__ import annotations

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()


class Base(DeclarativeBase):
    """Base declarativa común para las entidades persistentes."""


def url_base_datos() -> str:
    """Exige una URL de conexión explícita, cargada desde entorno/secreto."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL debe configurarse mediante variables de entorno")
    return url


engine = create_engine(url_base_datos(), pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
