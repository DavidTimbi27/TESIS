"""Crea la primera cuenta administradora mediante solicitud interactiva."""

from __future__ import annotations
from getpass import getpass
from sqlalchemy import select
from gateway.base_datos import SessionLocal
from gateway.api.v1 import hash_contrasena
from models import Rol, UsuarioSistema


def main() -> None:
    """Valida el nombre y guarda una contraseña bcrypt sin imprimirla."""
    nombre_usuario = input("Nombre de usuario administrador: ").strip()
    nombre_completo = input("Nombre completo: ").strip()
    contrasena = getpass("Contraseña (12 a 72 caracteres): ")
    confirmacion = getpass("Repita la contraseña: ")
    if len(contrasena) < 12 or len(contrasena) > 72 or contrasena != confirmacion:
        raise SystemExit("La contraseña debe tener 12-72 caracteres y coincidir")
    sesion = SessionLocal()
    try:
        if sesion.scalar(select(UsuarioSistema.id).where(UsuarioSistema.nombre_usuario == nombre_usuario)):
            raise SystemExit("Ese nombre de usuario ya existe")
        rol = sesion.scalar(select(Rol).where(Rol.nombre == "admin"))
        if rol is None:
            raise SystemExit("Falta el catálogo de roles; aplique alembic upgrade head")
        sesion.add(
            UsuarioSistema(
                nombre_usuario=nombre_usuario,
                nombre_completo=nombre_completo,
                password_hash=hash_contrasena(contrasena),
                rol_id=rol.id,
            )
        )
        sesion.commit()
        print("Cuenta administradora creada")
    finally:
        sesion.close()


if __name__ == "__main__":
    main()
