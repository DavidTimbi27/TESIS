"""Pruebas de seguridad HTTP: expiración, rotación, permisos y rate limit."""

from __future__ import annotations
import secrets
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from gateway.api.v1 import COOKIE_NAME, COOKIE_PATH, hash_contrasena
from gateway.base_datos import SessionLocal
from auth import generate_jwt
from main import app
from models import Rol, UsuarioSistema


@pytest.fixture
def cuentas():
    """Crea admin, operador y consulta con contraseñas bcrypt temporales."""
    sesion = SessionLocal()
    sufijo = secrets.token_hex(4)
    cuentas_creadas = {}
    try:
        for rol_nombre in ("admin", "operador", "consulta"):
            rol = sesion.scalar(select(Rol).where(Rol.nombre == rol_nombre))
            usuario = UsuarioSistema(
                nombre_usuario=f"{rol_nombre}_{sufijo}",
                nombre_completo=f"Cuenta {rol_nombre}",
                password_hash=hash_contrasena("UnaClave-Segura-2026!"),
                rol_id=rol.id,
            )
            sesion.add(usuario)
            sesion.flush()
            cuentas_creadas[rol_nombre] = usuario.id
        sesion.commit()
        return cuentas_creadas, sufijo
    finally:
        sesion.close()


def test_token_expirado_se_rechaza(cuentas):
    """La API no acepta access token cuya expiración ya transcurrió."""
    ids, _ = cuentas
    token = generate_jwt(ids["admin"], "admin", ttl_seconds=-5)
    cliente = TestClient(app, client=("198.51.100.51", 1234))
    respuesta = cliente.get("/api/v1/aulas", headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 401
    assert "expirado" in respuesta.json()["detail"].lower()


def test_refresh_rotado_reutilizado_revoca_sesiones(cuentas):
    """Reutilizar el refresh anterior revoca también el reemplazo vigente."""
    _, sufijo = cuentas
    cliente = TestClient(app, client=("198.51.100.52", 1234))
    login = cliente.post(
        "/api/v1/auth/login", json={"username": f"admin_{sufijo}", "password": "UnaClave-Segura-2026!"}
    )
    assert login.status_code == 200
    original = login.cookies[COOKIE_NAME]
    rotacion = cliente.post("/api/v1/auth/refresh")
    assert rotacion.status_code == 200
    assert rotacion.cookies[COOKIE_NAME] != original
    renovado = rotacion.cookies[COOKIE_NAME]
    cliente.cookies.set(COOKIE_NAME, original, path=COOKIE_PATH)
    reutilizacion = cliente.post("/api/v1/auth/refresh")
    assert reutilizacion.status_code == 401
    cliente.cookies.set(COOKIE_NAME, renovado, path=COOKIE_PATH)
    assert cliente.post("/api/v1/auth/refresh").status_code == 401


def test_rol_consulta_no_puede_crear_personas(cuentas):
    """Una cuenta de consulta recibe 403 al ejecutar una operación de operador."""
    ids, _ = cuentas
    token = generate_jwt(ids["consulta"], "consulta")
    cliente = TestClient(app, client=("198.51.100.53", 1234))
    respuesta = cliente.post(
        "/api/v1/personas",
        headers={"Authorization": f"Bearer {token}"},
        json={"nombres": "No", "apellidos": "Autorizado"},
    )
    assert respuesta.status_code == 403
    listado_usuarios = cliente.get("/api/v1/usuarios", headers={"Authorization": f"Bearer {token}"})
    assert listado_usuarios.status_code == 403


def test_rol_operador_no_puede_crear_personas(cuentas):
    """La creación de personas está reservada al rol administrador."""
    ids, _ = cuentas
    token = generate_jwt(ids["operador"], "operador")
    cliente = TestClient(app, client=("198.51.100.55", 1234))
    respuesta = cliente.post(
        "/api/v1/personas",
        headers={"Authorization": f"Bearer {token}"},
        json={"nombres": "No", "apellidos": "Autorizado"},
    )
    assert respuesta.status_code == 403


def test_login_bloquea_intentos_fallidos_por_direccion(cuentas):
    """El límite 5/minuto responde 429 al sexto intento de acceso fallido."""
    _, sufijo = cuentas
    cliente = TestClient(app, client=("198.51.100.54", 1234))
    payload = {"username": f"admin_{sufijo}", "password": "Contrasena-incorrecta"}
    for _ in range(5):
        assert cliente.post("/api/v1/auth/login", json=payload).status_code == 401
    assert cliente.post("/api/v1/auth/login", json=payload).status_code == 429
