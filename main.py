"""Aplicación web del Sistema de Gestión de Aulas.

Mantiene los modelos SQLite existentes y expone una API pequeña para que la
interfaz pueda sustituir estos datos por un servicio real sin cambiar la UI.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import models
from auth import decode_jwt, generate_jwt, validar_configuracion_jwt
from gateway.base_datos import SessionLocal
from gateway.dispositivos import DispositivoFactory
from gateway.semilla import cargar_horarios_piso3
from gateway.servicios.lector import GestorLectores, LectorTerminal
from gateway.servicios.pipeline import PipelineMarcaciones
from gateway.servicios.resolutor_clase import ResolutorDeClase
from gateway.api.limitador import limiter
from gateway.api.v1 import router as router_v1
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

app = FastAPI(title="Gateway Biométrico Universidad de Cuenca", version="1.0.0")
logger = logging.getLogger("gateway.api")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origen.strip()
        for origen in os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
        if origen.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def agregar_headers_seguridad(request, call_next):
    """Añade cabeceras defensivas comunes a respuestas HTTP."""
    inicio = time.perf_counter()
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    respuesta.headers["X-API-Time-Ms"] = f"{(time.perf_counter() - inicio) * 1000:.3f}"
    if request.url.scheme == "https":
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return respuesta


app.include_router(router_v1)


class RoomUpdates:
    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, subprotocol: str | None = None) -> None:
        await websocket.accept(subprotocol=subprotocol)
        self.connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.connections.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for websocket in list(self.connections):
            try:
                await websocket.send_json(message)
            except (RuntimeError, WebSocketDisconnect) as exc:
                logger.info("Se retiró WebSocket desconectado: %s", exc)
                self.disconnect(websocket)


room_updates = RoomUpdates()
lectores_terminales = GestorLectores()


class LoginRequest(BaseModel):
    pin: str = Field(min_length=3, max_length=32)


class UserCreate(BaseModel):
    nombre: str = Field(min_length=3, max_length=100)
    rol: str
    pin: str = Field(min_length=3, max_length=32)


ROOM_DETAILS: dict[int, dict[str, Any]] = {
    101: {"facultad": "Facultad de Ingeniería", "piso": "Piso 1", "capacidad": 40, "materia": ""},
    102: {"facultad": "Facultad de Ingeniería", "piso": "Piso 1", "capacidad": 45, "materia": "Cálculo II"},
    105: {"facultad": "Facultad de Ingeniería", "piso": "Piso 1", "capacidad": 40, "materia": ""},
    106: {"facultad": "Facultad de Ingeniería", "piso": "Piso 2", "capacidad": 35, "materia": ""},
    112: {"facultad": "Ciencias Químicas", "piso": "Piso 1", "capacidad": 32, "materia": ""},
    201: {"facultad": "Ciencias Químicas", "piso": "Piso 2", "capacidad": 35, "materia": "Orgánica I"},
    205: {"facultad": "Facultad de Medicina", "piso": "Piso 2", "capacidad": 50, "materia": ""},
    208: {"facultad": "Facultad de Medicina", "piso": "Piso 2", "capacidad": 38, "materia": ""},
    301: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    302: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    303: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    304: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 50, "materia": ""},
    305: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 36, "materia": ""},
    306: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    307: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    308: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
    309: {"facultad": "Facultad de Ingeniería", "piso": "Piso 3", "capacidad": 30, "materia": ""},
}


def seed_data() -> None:
    """Inserta usuarios demo/PIN conocidos únicamente en desarrollo local."""
    if os.getenv("APP_ENV", "production").lower() != "development":
        logger.info("APP_ENV no es development; se omitieron las cuentas de demostración")
        return
    session = models.SessionLocal()
    try:
        users = [
            (1, "María López", models.RolEnum.ADMIN, "001"),
            (1045, "Dr. Juan Pérez", models.RolEnum.DOCENTE, "1045"),
            (1046, "Dra. Elvia Jamil", models.RolEnum.DOCENTE, "1046"),
            (1047, "Ing. Lucas Mora", models.RolEnum.DOCENTE, "1047"),
            (3002, "Rosa Guamán", models.RolEnum.LIMPIEZA, "3002"),
        ]
        users.extend(
            [
                (2, "Ana Torres", models.RolEnum.ADMIN, "002"),
                (3, "Luis Herrera", models.RolEnum.ADMIN, "003"),
                (3003, "Marta Cardenas", models.RolEnum.LIMPIEZA, "3003"),
                (3004, "Jose Paredes", models.RolEnum.LIMPIEZA, "3004"),
                (3005, "Sofia Ramirez", models.RolEnum.LIMPIEZA, "3005"),
                (1048, "Dra. Paola Vega", models.RolEnum.DOCENTE, "1048"),
            ]
        )
        for user_id, name, role, pin in users:
            if not session.get(models.Usuario, user_id):
                session.add(models.Usuario(id=user_id, nombre=name, rol=role, pin_biometrico=pin))
        states = {
            101: models.AulaState.DISPONIBLE,
            102: models.AulaState.OCUPADA,
            105: models.AulaState.DISPONIBLE,
            106: models.AulaState.DISPONIBLE,
            112: models.AulaState.EN_LIMPIEZA,
            201: models.AulaState.OCUPADA,
            205: models.AulaState.EN_LIMPIEZA,
            208: models.AulaState.DISPONIBLE,
            301: models.AulaState.DISPONIBLE,
            302: models.AulaState.DISPONIBLE,
            303: models.AulaState.DISPONIBLE,
            304: models.AulaState.DISPONIBLE,
            305: models.AulaState.DISPONIBLE,
            306: models.AulaState.DISPONIBLE,
            307: models.AulaState.DISPONIBLE,
            308: models.AulaState.DISPONIBLE,
            309: models.AulaState.DISPONIBLE,
        }
        occupants = {102: 1045, 201: 1047}
        for room_id, state in states.items():
            room = session.get(models.Aula, room_id)
            if not room:
                session.add(
                    models.Aula(
                        id=room_id, nombre=f"Aula {room_id}", estado=state, ocupante_actual_id=occupants.get(room_id)
                    )
                )
        session.commit()
    finally:
        session.close()


def serialize_room(room: models.Aula) -> dict[str, Any]:
    details = ROOM_DETAILS.get(
        room.id, {"facultad": "Campus Central", "piso": "Piso 1", "capacidad": 30, "materia": ""}
    )
    return {
        "id": room.id,
        "nombre": room.nombre,
        "estado": room.estado.value,
        "ocupante": room.ocupante_actual.nombre if room.ocupante_actual else None,
        **details,
    }


def serialize_user(user: models.Usuario) -> dict[str, Any]:
    return {"id": user.id, "nombre": user.nombre, "rol": user.rol.value}


def verify_admin(authorization: str | None) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Sesión requerida")
    try:
        payload = decode_jwt(authorization.removeprefix("Bearer "))
        if payload.get("role") not in {models.RolEnum.ADMIN.value, models.RolSistema.ADMIN.value}:
            raise HTTPException(status_code=403, detail="Solo un administrador puede gestionar usuarios")
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def verify_legacy_token(authorization: str | None, roles: set[str] | None = None) -> dict[str, Any]:
    """Valida Bearer en rutas temporales y comprueba rol cuando corresponde."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Se requiere una sesión")
    try:
        carga = decode_jwt(authorization.removeprefix("Bearer "))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    if roles and carga.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Rol insuficiente")
    return carga


@app.on_event("startup")
def startup() -> None:
    """Carga semilla únicamente en desarrollo e inicia lectores reales configurados."""
    validar_configuracion_jwt()
    seed_data()
    if os.getenv("APP_ENV", "production").lower() == "development":
        cargar_horarios_piso3()
    session = models.SessionLocal()
    try:
        terminals = session.query(models.Terminal).all()
        pipeline = PipelineMarcaciones(SessionLocal, resolutor=ResolutorDeClase())
        modo = os.getenv("MODO_DISPOSITIVOS", "simulado").lower()
        if modo not in {"simulado", "real"}:
            raise RuntimeError("MODO_DISPOSITIVOS debe ser simulado o real")
        if modo == "real":
            for terminal in terminals:
                dispositivo = DispositivoFactory.crear(terminal.nombre, terminal.ip, terminal.puerto, modo=modo)
                terminal.modo = modo
                session.commit()
                lectores_terminales.agregar(
                    LectorTerminal(terminal.id, dispositivo, pipeline, al_cambiar_estado=_guardar_estado_terminal)
                )
    finally:
        session.close()


def _guardar_estado_terminal(terminal_id: int, conectado: bool) -> None:
    """Persiste estado y última conexión usando una sesión propia del hilo."""
    session = SessionLocal()
    try:
        terminal = session.get(models.Terminal, terminal_id)
        if terminal:
            estado_anterior = terminal.estado
            estado_nuevo = models.EstadoTerminal.CONECTADO if conectado else models.EstadoTerminal.DESCONECTADO
            terminal.estado = estado_nuevo
            if conectado:
                terminal.ultima_conexion = models.ahora_utc()
            if estado_anterior != estado_nuevo:
                texto = "conectado" if conectado else "desconectado"
                session.add(
                    models.AlertaSistema(
                        terminal_id=terminal.id, tipo=f"terminal_{texto}", detalle=f"Terminal {terminal.nombre} {texto}"
                    )
                )
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@app.on_event("shutdown")
def shutdown() -> None:
    """Detiene los lectores y libera conexiones pyzk antes de salir."""
    lectores_terminales.detener_todos()


@app.get("/api/aulas", deprecated=True)
def classrooms(authorization: str | None = Header(default=None)) -> list[dict[str, Any]]:
    verify_legacy_token(authorization)
    seed_data()
    session = models.SessionLocal()
    try:
        return [serialize_room(room) for room in session.query(models.Aula).order_by(models.Aula.id).all()]
    finally:
        session.close()


@app.post("/api/auth/login", deprecated=True)
@limiter.limit("5/minute")
def login(data: LoginRequest, request: Request) -> dict[str, Any]:
    if os.getenv("APP_ENV", "production").lower() != "development":
        raise HTTPException(status_code=410, detail="El login heredado por PIN está deshabilitado fuera de desarrollo")
    seed_data()
    session = models.SessionLocal()
    try:
        user = session.query(models.Usuario).filter_by(pin_biometrico=data.pin).first()
        if not user:
            raise HTTPException(status_code=401, detail="PIN no reconocido")
        return {"token": generate_jwt(user.id, user.rol.value), "usuario": serialize_user(user)}
    finally:
        session.close()


@app.get("/api/usuarios", deprecated=True)
def users(authorization: str | None = Header(default=None)) -> list[dict[str, Any]]:
    verify_legacy_token(authorization)
    seed_data()
    session = models.SessionLocal()
    try:
        return [serialize_user(user) for user in session.query(models.Usuario).order_by(models.Usuario.id).all()]
    finally:
        session.close()


@app.post("/api/usuarios", status_code=201, deprecated=True)
def create_user(data: UserCreate, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    verify_admin(authorization)
    try:
        role = models.RolEnum(data.rol.upper())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Rol inválido") from exc
    session = models.SessionLocal()
    try:
        if session.query(models.Usuario).filter_by(pin_biometrico=data.pin).first():
            raise HTTPException(status_code=409, detail="Ese PIN ya está asignado")
        next_id = (session.query(models.Usuario.id).order_by(models.Usuario.id.desc()).first() or [0])[0] + 1
        user = models.Usuario(id=next_id, nombre=data.nombre.strip(), rol=role, pin_biometrico=data.pin)
        session.add(user)
        session.commit()
        session.refresh(user)
        return serialize_user(user)
    finally:
        session.close()


@app.post("/api/aulas/{room_id}/limpieza/iniciar", deprecated=True)
async def start_cleaning(room_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    verify_legacy_token(authorization, {"ADMIN", "admin", "operador", "LIMPIEZA"})
    return await change_cleaning(room_id, models.AulaState.EN_LIMPIEZA)


@app.post("/api/aulas/{room_id}/limpieza/finalizar", deprecated=True)
async def finish_cleaning(room_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    verify_legacy_token(authorization, {"ADMIN", "admin", "operador", "LIMPIEZA"})
    return await change_cleaning(room_id, models.AulaState.DISPONIBLE)


async def change_cleaning(room_id: int, state: models.AulaState) -> dict[str, Any]:
    session = models.SessionLocal()
    try:
        room = session.get(models.Aula, room_id)
        if not room:
            raise HTTPException(status_code=404, detail="Aula no encontrada")
        if state == models.AulaState.EN_LIMPIEZA and room.estado == models.AulaState.OCUPADA:
            raise HTTPException(status_code=409, detail="El aula está ocupada")
        room.estado = state
        if state == models.AulaState.EN_LIMPIEZA:
            room.ocupante_actual_id = None
        session.commit()
        session.refresh(room)
        updated_room = serialize_room(room)
        await room_updates.broadcast({"type": "aula_actualizada", "aula": updated_room})
        return updated_room
    finally:
        session.close()


@app.websocket("/ws/aulas")
@app.websocket("/api/v1/ws/eventos")
async def classroom_updates(websocket: WebSocket) -> None:
    """Envía eventos de aula, marcaciones y alertas a cuentas autenticadas."""
    protocolos = websocket.scope.get("subprotocols", [])
    token_acceso = next((protocolo for protocolo in protocolos if protocolo != "bearer"), None)
    if not token_acceso:
        await websocket.close(code=4401)
        return
    try:
        carga = decode_jwt(token_acceso)
        usuario_id = int(carga["sub"])
    except (ValueError, KeyError, TypeError):
        await websocket.close(code=4401)
        return
    sesion_autenticacion = SessionLocal()
    try:
        cuenta = sesion_autenticacion.get(models.UsuarioSistema, usuario_id)
        if cuenta is None or not cuenta.activo or carga.get("role") != cuenta.rol.nombre:
            await websocket.close(code=4403)
            return
    finally:
        sesion_autenticacion.close()
    await room_updates.connect(websocket, subprotocol="bearer")
    try:
        session = models.SessionLocal()
        try:
            ultima_marcacion = session.query(models.Marcacion.id).order_by(models.Marcacion.id.desc()).first()
            ultima_alerta = session.query(models.AlertaSistema.id).order_by(models.AlertaSistema.id.desc()).first()
            ultimo_id = ultima_marcacion[0] if ultima_marcacion else 0
            ultima_alerta_id = ultima_alerta[0] if ultima_alerta else 0
        finally:
            session.close()
        while True:
            # El sondeo de PostgreSQL también recoge eventos insertados por la CLI.
            session = models.SessionLocal()
            try:
                nuevas = (
                    session.query(models.Marcacion)
                    .filter(models.Marcacion.id > ultimo_id)
                    .order_by(models.Marcacion.id)
                    .limit(100)
                    .all()
                )
                mensajes = [
                    {
                        "type": "marcacion",
                        "id": fila.id,
                        "terminal_id": fila.terminal_id,
                        "user_id_terminal": fila.user_id_terminal,
                        "persona_id": fila.persona_id,
                        "fecha_hora": fila.fecha_hora.isoformat(),
                        "tipo": fila.tipo.value,
                    }
                    for fila in nuevas
                ]
                if nuevas:
                    ultimo_id = nuevas[-1].id
                alertas = (
                    session.query(models.AlertaSistema)
                    .filter(models.AlertaSistema.id > ultima_alerta_id)
                    .order_by(models.AlertaSistema.id)
                    .limit(100)
                    .all()
                )
                mensajes.extend(
                    {
                        "type": "alerta",
                        "id": alerta.id,
                        "terminal_id": alerta.terminal_id,
                        "detalle": alerta.detalle,
                        "fecha_hora": alerta.creado_en.isoformat(),
                    }
                    for alerta in alertas
                )
                if alertas:
                    ultima_alerta_id = alertas[-1].id
            finally:
                session.close()
            for mensaje in mensajes:
                await websocket.send_json(mensaje)
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        logger.debug("Cliente WebSocket desconectado")
    finally:
        room_updates.disconnect(websocket)


frontend_compilado = Path(__file__).parent / "frontend" / "dist"
if not frontend_compilado.is_dir():
    raise RuntimeError("No existe frontend/dist; ejecute npm ci && npm run build en frontend/")
app.mount("/", StaticFiles(directory=frontend_compilado, html=True), name="react")
