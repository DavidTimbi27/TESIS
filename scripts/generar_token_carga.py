"""Emite un JWT temporal para Locust solo en desarrollo/pruebas."""

from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

from auth import generate_jwt
from gateway.base_datos import SessionLocal
from models import UsuarioSistema


def main() -> None:
    """Valida entorno, cuenta activa y duración antes de imprimir el token."""
    load_dotenv()
    if os.getenv("APP_ENV", "production").lower() not in {"development", "test"}:
        raise SystemExit("El token de carga solo se emite en APP_ENV=development o test")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usuario-id", type=int, required=True)
    parser.add_argument("--minutos", type=int, default=25)
    argumentos = parser.parse_args()
    if not 16 <= argumentos.minutos <= 60:
        parser.error("--minutos debe estar entre 16 y 60")
    sesion = SessionLocal()
    try:
        usuario = sesion.get(UsuarioSistema, argumentos.usuario_id)
        if usuario is None or not usuario.activo:
            parser.error("La cuenta debe existir y estar activa en la base configurada")
        token = generate_jwt(usuario.id, usuario.rol.nombre, argumentos.minutos * 60)
        print(token)
    finally:
        sesion.close()


if __name__ == "__main__":
    main()
