"""Funciones JWT heredadas con clave obligatoria desde el entorno."""

from __future__ import annotations

import os
import time
from typing import Any

import jwt

ALGORITHM = "HS256"


def _clave_jwt() -> str:
    """Obtiene una clave fuerte de entorno y rechaza la configuración débil."""
    clave = os.getenv("JWT_SECRET", "")
    if len(clave.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET debe contener al menos 32 bytes aleatorios")
    return clave


def validar_configuracion_jwt() -> None:
    """Falla al iniciar si JWT_SECRET falta o no alcanza la longitud mínima."""
    _clave_jwt()


def generate_jwt(user_id: int, role: str, ttl_seconds: int = 3600) -> str:
    """Emite un JWT con sujeto, rol y expiración para compatibilidad temporal."""
    ahora = int(time.time())
    return jwt.encode(
        {"sub": str(user_id), "role": role, "iat": ahora, "exp": ahora + ttl_seconds}, _clave_jwt(), algorithm=ALGORITHM
    )


def decode_jwt(token: str) -> dict[str, Any]:
    """Verifica firma y expiración y expresa errores como ValueError."""
    try:
        return jwt.decode(token, _clave_jwt(), algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("Token expirado") from exc
    except jwt.InvalidTokenError as exc:
        raise ValueError(f"Token inválido: {exc}") from exc
