"""API REST v1, autenticación rotativa y operaciones del gateway académico."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import secrets
from datetime import datetime, time as Hora, timedelta, timezone
from typing import Annotated, Any, Callable

import bcrypt
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import models
from auth import decode_jwt, generate_jwt
from gateway.base_datos import SessionLocal
from gateway.api.limitador import limiter

router = APIRouter(prefix="/api/v1")
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
COOKIE_NAME = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def obtener_sesion():
    """Abre una unidad de trabajo y la cierra al concluir la petición."""
    sesion = SessionLocal()
    try:
        yield sesion
    finally:
        sesion.close()


Sesion = Annotated[Session, Depends(obtener_sesion)]


class LoginEntrada(BaseModel):
    """Credenciales de acceso de una cuenta de plataforma."""

    username: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=12, max_length=72)

    @field_validator("password")
    @classmethod
    def validar_longitud_bcrypt(cls, valor: str) -> str:
        """Limita longitud UTF-8 real a 72 bytes soportados por bcrypt."""
        if len(valor.encode("utf-8")) > 72:
            raise ValueError("La contraseña supera los 72 bytes permitidos")
        return valor


class UsuarioEntrada(BaseModel):
    """Campos mínimos para crear una cuenta con rol asignado."""

    nombre_usuario: str = Field(min_length=3, max_length=120)
    nombre_completo: str = Field(min_length=3, max_length=160)
    contrasena: str = Field(min_length=12, max_length=72)
    rol: models.RolSistema

    @field_validator("contrasena")
    @classmethod
    def validar_longitud_bcrypt(cls, valor: str) -> str:
        """Impide guardar una contraseña que bcrypt truncaría por bytes."""
        if len(valor.encode("utf-8")) > 72:
            raise ValueError("La contraseña supera los 72 bytes permitidos")
        return valor


class PersonaEntrada(BaseModel):
    """Datos institucionales básicos de una persona biométrica."""

    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(default="", max_length=100)
    codigo_institucional: str | None = Field(default=None, max_length=40)
    rol: str = Field(default="administrativo", max_length=30)
    activo: bool = True


class TerminalEntrada(BaseModel):
    """Configuración de red para crear un terminal biométrico."""

    nombre: str = Field(min_length=2, max_length=120)
    ip: str = Field(min_length=3, max_length=255)
    puerto: int = Field(default=4370, ge=1, le=65535)
    aula_id: int | None = None
    modo: str = Field(default="simulado", pattern="^(simulado|real)$")


class AulaEntrada(BaseModel):
    """Datos editables de un aula."""

    nombre: str = Field(min_length=2, max_length=120)
    capacidad: int | None = Field(default=None, ge=1, le=1000)
    piso: str | None = Field(default=None, max_length=60)
    facultad: str | None = Field(default=None, max_length=120)


class HorarioEntrada(BaseModel):
    """Bloque lectivo validado antes de crear o actualizar horario."""

    aula_id: int = Field(gt=0)
    profesor_id: int = Field(gt=0)
    materia_id: int = Field(gt=0)
    dia_semana: int = Field(ge=0, le=6)
    hora_inicio: str
    hora_fin: str
    periodo_id: int = Field(gt=0)

    @field_validator("hora_inicio", "hora_fin")
    @classmethod
    def validar_hora(cls, valor: str) -> str:
        """Acepta horas estrictas HH:MM para evitar rangos ambiguos."""
        try:
            datetime.strptime(valor, "%H:%M")
        except ValueError as exc:
            raise ValueError("La hora debe usar el formato HH:MM") from exc
        return valor


def hash_contrasena(contrasena: str) -> str:
    """Genera hash bcrypt con sal aleatoria para una contraseña."""
    if len(contrasena.encode("utf-8")) > 72:
        raise ValueError("La contraseña supera los 72 bytes permitidos")
    return bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    """Compara una contraseña en tiempo constante con su hash bcrypt."""
    try:
        return bcrypt.checkpw(contrasena.encode("utf-8"), hash_guardado.encode("ascii"))
    except (ValueError, TypeError):
        return False


def _crear_refresh(sesion: Session, usuario: models.UsuarioSistema) -> str:
    """Genera valor opaco, guarda solo su hash y devuelve texto de cookie."""
    valor = secrets.token_urlsafe(48)
    dias = int(os.getenv("JWT_REFRESH_DIAS", "7"))
    sesion.add(
        models.RefreshToken(
            usuario_id=usuario.id,
            token_hash=hashlib.sha256(valor.encode()).hexdigest(),
            vence_en=datetime.now(timezone.utc) + timedelta(days=dias),
        )
    )
    return valor


def _establecer_cookie(respuesta: Response, valor: str) -> None:
    """Configura refresh token solo HTTP, restringido al endpoint de auth."""
    dias = int(os.getenv("JWT_REFRESH_DIAS", "7"))
    respuesta.set_cookie(
        COOKIE_NAME,
        valor,
        max_age=dias * 86400,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="strict",
        path=COOKIE_PATH,
    )


def _borrar_cookie(respuesta: Response) -> None:
    """Retira la cookie en el mismo path usado durante su creación."""
    respuesta.delete_cookie(
        COOKIE_NAME,
        path=COOKIE_PATH,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        samesite="strict",
    )


def _respuesta_refresh_denegado(detalle: str) -> JSONResponse:
    """Responde 401 y borra la cookie también en caminos de error."""
    respuesta = JSONResponse(status_code=401, content={"detail": detalle})
    _borrar_cookie(respuesta)
    return respuesta


def usuario_actual(token: Annotated[str | None, Depends(oauth2)], sesion: Sesion) -> models.UsuarioSistema:
    """Valida JWT y carga una cuenta activa desde PostgreSQL."""
    if not token:
        raise HTTPException(
            status_code=401, detail="Se requiere un access token", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        carga = decode_jwt(token)
        usuario_id = int(carga["sub"])
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=401, detail=str(exc), headers={"WWW-Authenticate": "Bearer"}) from exc
    usuario = sesion.scalar(
        select(models.UsuarioSistema)
        .options(joinedload(models.UsuarioSistema.rol))
        .where(models.UsuarioSistema.id == usuario_id)
    )
    if usuario is None or not usuario.activo:
        raise HTTPException(status_code=401, detail="La cuenta no existe o está desactivada")
    return usuario


def requiere_rol(*roles: models.RolSistema) -> Callable[..., models.UsuarioSistema]:
    """Construye una dependencia que exige uno de los roles indicados."""

    def validar(usuario: Annotated[models.UsuarioSistema, Depends(usuario_actual)]) -> models.UsuarioSistema:
        if usuario.rol.nombre not in {rol.value for rol in roles}:
            raise HTTPException(status_code=403, detail="El rol no tiene permiso para esta operación")
        return usuario

    return validar


Admin = Annotated[models.UsuarioSistema, Depends(requiere_rol(models.RolSistema.ADMIN))]
Operador = Annotated[models.UsuarioSistema, Depends(requiere_rol(models.RolSistema.ADMIN, models.RolSistema.OPERADOR))]
Consulta = Annotated[
    models.UsuarioSistema,
    Depends(requiere_rol(models.RolSistema.ADMIN, models.RolSistema.OPERADOR, models.RolSistema.CONSULTA)),
]


def _nombre_usuario(usuario: models.UsuarioSistema) -> dict[str, Any]:
    """Serializa cuenta sin exponer el hash de contraseña."""
    return {
        "id": usuario.id,
        "nombre": usuario.nombre_completo,
        "nombre_usuario": usuario.nombre_usuario,
        "rol": usuario.rol.nombre,
        "activo": usuario.activo,
    }


def _serializar_aula(aula: models.Aula) -> dict[str, Any]:
    """Adapta metadatos persistidos al formato que usa la UI actual."""
    return {
        "id": aula.id,
        "nombre": aula.nombre,
        # La UI y los filtros consumen estados canonicos en minusculas.
        "estado": aula.estado.value.lower(),
        "ocupante": aula.ocupante_actual.nombre if aula.ocupante_actual else None,
        "facultad": aula.facultad or "Campus Central",
        "piso": aula.piso or "Piso 1",
        "capacidad": aula.capacidad or 30,
        "materia": "",
    }


def _crear_auditoria(
    sesion: Session, usuario: models.UsuarioSistema, accion: str, entidad: str, entidad_id: int | None
) -> None:
    """Registra actor y recurso modificado en la misma transacción."""
    sesion.add(
        models.Auditoria(
            usuario_sistema_id=usuario.id,
            accion=accion,
            entidad=entidad,
            entidad_id=str(entidad_id) if entidad_id else None,
        )
    )


@router.post("/auth/login")
@limiter.limit(os.getenv("RATE_LIMIT_LOGIN", "5/minute"))
def login(datos: LoginEntrada, request: Request, response: Response, sesion: Sesion) -> dict[str, Any]:
    """Verifica cuenta, aplica límite IP y entrega access token y cookie."""
    usuario = sesion.scalar(
        select(models.UsuarioSistema)
        .options(joinedload(models.UsuarioSistema.rol))
        .where(models.UsuarioSistema.nombre_usuario == datos.username)
    )
    if usuario is None or not usuario.activo:
        bcrypt.checkpw(datos.password.encode("utf-8"), bcrypt.hashpw(b"cuenta-inexistente", bcrypt.gensalt(rounds=12)))
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
    if not verificar_contrasena(datos.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
    access = generate_jwt(usuario.id, usuario.rol.nombre, int(os.getenv("JWT_ACCESS_MINUTOS", "15")) * 60)
    refresh = _crear_refresh(sesion, usuario)
    _establecer_cookie(response, refresh)
    _crear_auditoria(sesion, usuario, "inicio_sesion", "usuarios_sistema", usuario.id)
    sesion.commit()
    return {"access_token": access, "token_type": "bearer", "usuario": _nombre_usuario(usuario)}


@router.post("/auth/refresh")
def refrescar(request: Request, response: Response, sesion: Sesion) -> Any:
    """Rota refresh token; reutilizar uno revocado invalida las sesiones activas."""
    valor = request.cookies.get(COOKIE_NAME)
    if not valor:
        return _respuesta_refresh_denegado("Falta la cookie refresh")
    huella = hashlib.sha256(valor.encode()).hexdigest()
    token = sesion.scalar(select(models.RefreshToken).where(models.RefreshToken.token_hash == huella).with_for_update())
    if token is None:
        return _respuesta_refresh_denegado("Refresh token inválido")
    if token.revocado:
        sesion.query(models.RefreshToken).filter_by(usuario_id=token.usuario_id, revocado=False).update(
            {models.RefreshToken.revocado: True}, synchronize_session=False
        )
        sesion.commit()
        return _respuesta_refresh_denegado("Refresh token reutilizado; sesiones revocadas")
    vence = token.vence_en
    if vence.tzinfo is None:
        vence = vence.replace(tzinfo=timezone.utc)
    if vence <= datetime.now(timezone.utc):
        token.revocado = True
        sesion.commit()
        return _respuesta_refresh_denegado("Refresh token expirado")
    usuario = sesion.scalar(
        select(models.UsuarioSistema)
        .options(joinedload(models.UsuarioSistema.rol))
        .where(models.UsuarioSistema.id == token.usuario_id)
    )
    if usuario is None or not usuario.activo:
        token.revocado = True
        sesion.commit()
        return _respuesta_refresh_denegado("La cuenta está desactivada")
    token.revocado = True
    nuevo = _crear_refresh(sesion, usuario)
    sesion.commit()
    _establecer_cookie(response, nuevo)
    access = generate_jwt(usuario.id, usuario.rol.nombre, int(os.getenv("JWT_ACCESS_MINUTOS", "15")) * 60)
    return {"access_token": access, "token_type": "bearer", "usuario": _nombre_usuario(usuario)}


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, sesion: Sesion) -> Response:
    """Revoca el refresh token de la cookie aunque el access token haya expirado."""
    valor = request.cookies.get(COOKIE_NAME)
    if valor:
        huella = hashlib.sha256(valor.encode()).hexdigest()
        token = sesion.scalar(
            select(models.RefreshToken).where(models.RefreshToken.token_hash == huella).with_for_update()
        )
        if token and not token.revocado:
            token.revocado = True
            sesion.commit()
    _borrar_cookie(response)
    return response


@router.get("/usuarios")
def listar_usuarios(sesion: Sesion, usuario: Admin) -> list[dict[str, Any]]:
    """Lista cuentas públicas para administración y consulta autenticada."""
    cuentas = sesion.scalars(
        select(models.UsuarioSistema).options(joinedload(models.UsuarioSistema.rol)).order_by(models.UsuarioSistema.id)
    ).all()
    return [_nombre_usuario(cuenta) for cuenta in cuentas]


@router.post("/usuarios", status_code=201)
def crear_usuario(datos: UsuarioEntrada, sesion: Sesion, actor: Admin) -> dict[str, Any]:
    """Crea una cuenta con bcrypt y permiso exclusivo de administración."""
    rol = sesion.scalar(select(models.Rol).where(models.Rol.nombre == datos.rol.value))
    if rol is None:
        raise HTTPException(status_code=500, detail="El catálogo de roles no está sembrado")
    usuario = models.UsuarioSistema(
        nombre_usuario=datos.nombre_usuario,
        nombre_completo=datos.nombre_completo.strip(),
        password_hash=hash_contrasena(datos.contrasena),
        rol_id=rol.id,
    )
    sesion.add(usuario)
    try:
        sesion.flush()
        _crear_auditoria(sesion, actor, "crear_usuario", "usuarios_sistema", usuario.id)
        sesion.commit()
        sesion.refresh(usuario)
        return _nombre_usuario(usuario)
    except IntegrityError as exc:
        sesion.rollback()
        raise HTTPException(status_code=409, detail="El nombre de usuario ya está registrado") from exc


@router.get("/aulas")
def listar_aulas(sesion: Sesion, usuario: Consulta) -> list[dict[str, Any]]:
    """Lista aulas ordenadas para dashboard y cliente de ocupación."""
    aulas = sesion.scalars(
        select(models.Aula).options(joinedload(models.Aula.ocupante_actual)).order_by(models.Aula.id)
    ).all()
    return [_serializar_aula(aula) for aula in aulas]


@router.post("/aulas", status_code=201)
def crear_aula(datos: AulaEntrada, sesion: Sesion, actor: Admin) -> dict[str, Any]:
    """Registra aula y deja traza de auditoría."""
    aula = models.Aula(**datos.model_dump())
    sesion.add(aula)
    sesion.flush()
    _crear_auditoria(sesion, actor, "crear_aula", "aulas", aula.id)
    sesion.commit()
    return _serializar_aula(aula)


@router.post("/aulas/{aula_id}/limpieza/{accion}")
def cambiar_limpieza(aula_id: int, accion: str, sesion: Sesion, actor: Operador) -> dict[str, Any]:
    """Cambia estado del aula a limpieza o disponible para operadores."""
    aula = sesion.get(models.Aula, aula_id)
    if aula is None:
        raise HTTPException(status_code=404, detail="Aula no encontrada")
    if accion not in {"iniciar", "finalizar"}:
        raise HTTPException(status_code=422, detail="Acción de limpieza inválida")
    if accion == "iniciar" and aula.estado == models.AulaState.OCUPADA:
        raise HTTPException(status_code=409, detail="El aula está ocupada")
    aula.estado = models.AulaState.EN_LIMPIEZA if accion == "iniciar" else models.AulaState.DISPONIBLE
    if accion == "iniciar":
        aula.ocupante_actual_id = None
    _crear_auditoria(sesion, actor, f"limpieza_{accion}", "aulas", aula.id)
    sesion.commit()
    sesion.refresh(aula)
    return _serializar_aula(aula)


@router.get("/terminales")
def listar_terminales(sesion: Sesion, usuario: Consulta) -> list[dict[str, Any]]:
    """Lista estado operativo y datos de red no secretos de terminales."""
    filas = sesion.scalars(select(models.Terminal).order_by(models.Terminal.id)).all()
    return [
        {
            "id": t.id,
            "nombre": t.nombre,
            "ip": t.ip,
            "puerto": t.puerto,
            "aula_id": t.aula_id,
            "estado": t.estado.value,
            "ultima_conexion": t.ultima_conexion.isoformat() if t.ultima_conexion else None,
            "modo": t.modo,
        }
        for t in filas
    ]


@router.post("/terminales", status_code=201)
def crear_terminal(datos: TerminalEntrada, sesion: Sesion, actor: Admin) -> dict[str, Any]:
    """Registra terminal y escribe su alta en auditoría."""
    terminal = models.Terminal(**datos.model_dump())
    sesion.add(terminal)
    try:
        sesion.flush()
        _crear_auditoria(sesion, actor, "crear_terminal", "terminales", terminal.id)
        sesion.commit()
    except IntegrityError as exc:
        sesion.rollback()
        raise HTTPException(status_code=409, detail="Nombre de terminal repetido o aula inexistente") from exc
    return {
        "id": terminal.id,
        "nombre": terminal.nombre,
        "ip": terminal.ip,
        "puerto": terminal.puerto,
        "aula_id": terminal.aula_id,
        "estado": terminal.estado.value,
        "modo": terminal.modo,
    }


@router.get("/personas")
def listar_personas(sesion: Sesion, usuario: Consulta, pagina: int = 1, tamano: int = 50) -> dict[str, Any]:
    """Devuelve personas paginadas, sin cargar marcaciones relacionadas."""
    tamano = min(max(tamano, 1), 200)
    consulta = select(models.Persona).order_by(models.Persona.id).offset((max(pagina, 1) - 1) * tamano).limit(tamano)
    filas = sesion.scalars(consulta).all()
    return {
        "items": [
            {
                "id": p.id,
                "nombres": p.nombres,
                "apellidos": p.apellidos,
                "codigo_institucional": p.codigo_institucional,
                "rol": p.rol,
                "activo": p.activo,
            }
            for p in filas
        ],
        "pagina": max(pagina, 1),
        "tamano": tamano,
    }


@router.post("/personas", status_code=201)
def crear_persona(datos: PersonaEntrada, sesion: Sesion, actor: Admin) -> dict[str, Any]:
    """Registra una persona y guarda evidencia de su creación."""
    persona = models.Persona(**datos.model_dump())
    sesion.add(persona)
    try:
        sesion.flush()
        _crear_auditoria(sesion, actor, "crear_persona", "personas", persona.id)
        sesion.commit()
        return {"id": persona.id, **datos.model_dump()}
    except IntegrityError as exc:
        sesion.rollback()
        raise HTTPException(status_code=409, detail="El código institucional ya está registrado") from exc


def _consulta_marcaciones(
    sesion: Session,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    aula_id: int | None = None,
    persona_id: int | None = None,
    materia_id: int | None = None,
):
    """Construye la consulta compartida por la tabla y sus exportaciones."""
    consulta = select(models.Marcacion).join(models.Terminal).order_by(models.Marcacion.fecha_hora.desc())
    if desde is not None:
        consulta = consulta.where(models.Marcacion.fecha_hora >= desde)
    if hasta is not None:
        consulta = consulta.where(models.Marcacion.fecha_hora <= hasta)
    if aula_id is not None:
        consulta = consulta.where(models.Terminal.aula_id == aula_id)
    if persona_id is not None:
        consulta = consulta.where(models.Marcacion.persona_id == persona_id)
    if materia_id is not None:
        clase = (
            select(1)
            .select_from(models.SesionClase)
            .join(models.Horario, models.Horario.id == models.SesionClase.horario_id)
            .where(
                models.SesionClase.profesor_id == models.Marcacion.persona_id,
                models.SesionClase.aula_id == models.Terminal.aula_id,
                models.Horario.materia_id == materia_id,
                models.SesionClase.fecha
                == func.date_trunc("day", func.timezone("America/Guayaquil", models.Marcacion.fecha_hora)),
            )
        )
        consulta = consulta.where(exists(clase))
    return consulta


@router.get("/marcaciones")
def listar_marcaciones(
    sesion: Sesion,
    usuario: Consulta,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    aula_id: int | None = None,
    persona_id: int | None = None,
    materia_id: int | None = None,
    pagina: int = 1,
    tamano: int = 50,
) -> dict[str, Any]:
    """Lista marcaciones paginadas con filtros temporales, aula y persona."""
    tamano = min(max(tamano, 1), 200)
    consulta = _consulta_marcaciones(sesion, desde, hasta, aula_id, persona_id, materia_id)
    filas = sesion.scalars(consulta.offset((max(pagina, 1) - 1) * tamano).limit(tamano)).all()
    return {
        "items": [
            {
                "id": m.id,
                "terminal_id": m.terminal_id,
                "aula_id": m.terminal.aula_id,
                "user_id_terminal": m.user_id_terminal,
                "persona_id": m.persona_id,
                "fecha_hora": m.fecha_hora.isoformat(),
                "tipo": m.tipo.value,
                "metodo_verificacion": m.metodo_verificacion,
                "procesada": m.procesada,
            }
            for m in filas
        ],
        "pagina": max(pagina, 1),
        "tamano": tamano,
    }


@router.get("/ocupacion")
def consultar_ocupacion(sesion: Sesion, usuario: Consulta) -> list[dict[str, Any]]:
    """Expone por aula su estado y terminales conectados actualmente."""
    aulas = (
        sesion.scalars(
            select(models.Aula)
            .options(joinedload(models.Aula.terminales), joinedload(models.Aula.ocupante_actual))
            .order_by(models.Aula.id)
        )
        .unique()
        .all()
    )
    return [
        {
            **_serializar_aula(aula),
            "terminales_en_linea": sum(t.estado == models.EstadoTerminal.CONECTADO for t in aula.terminales),
            "terminales_total": len(aula.terminales),
        }
        for aula in aulas
    ]


@router.get("/sesiones-clase")
def listar_sesiones(
    sesion: Sesion, usuario: Consulta, desde: datetime | None = None, hasta: datetime | None = None
) -> list[dict[str, Any]]:
    """Lista sesiones académicas y conserva las entradas sin horario."""
    consulta = select(models.SesionClase).order_by(models.SesionClase.fecha.desc())
    if desde is not None:
        consulta = consulta.where(models.SesionClase.fecha >= desde)
    if hasta is not None:
        consulta = consulta.where(models.SesionClase.fecha <= hasta)
    filas = sesion.scalars(consulta).all()
    return [
        {
            "id": c.id,
            "horario_id": c.horario_id,
            "fecha": c.fecha.isoformat(),
            "hora_real_inicio": c.hora_real_inicio.isoformat() if c.hora_real_inicio else None,
            "hora_real_fin": c.hora_real_fin.isoformat() if c.hora_real_fin else None,
            "profesor_id": c.profesor_id,
            "aula_id": c.aula_id,
            "origen": c.origen,
            "estado": c.estado,
        }
        for c in filas
    ]


@router.get("/alertas")
def listar_alertas(sesion: Sesion, usuario: Consulta, pagina: int = 1, tamano: int = 50) -> dict[str, Any]:
    """Devuelve alertas recientes con paginaciÃ³n estable."""
    tamano = min(max(tamano, 1), 200)
    consulta = select(models.AlertaSistema).order_by(
        models.AlertaSistema.creado_en.desc(), models.AlertaSistema.id.desc()
    )
    filas = sesion.scalars(consulta.offset((max(pagina, 1) - 1) * tamano).limit(tamano)).all()
    return {
        "items": [
            {
                "id": a.id,
                "terminal_id": a.terminal_id,
                "tipo": a.tipo,
                "detalle": a.detalle,
                "creado_en": a.creado_en.isoformat(),
            }
            for a in filas
        ],
        "pagina": max(pagina, 1),
        "tamano": tamano,
    }


@router.get("/materias")
def listar_materias(sesion: Sesion, usuario: Consulta) -> list[dict[str, Any]]:
    """Provee el catálogo requerido al editor de horarios."""
    return [
        {"id": m.id, "nombre": m.nombre, "codigo": m.codigo}
        for m in sesion.scalars(select(models.Materia).order_by(models.Materia.nombre)).all()
    ]


@router.get("/periodos")
def listar_periodos(sesion: Sesion, usuario: Consulta) -> list[dict[str, Any]]:
    """Provee periodos lectivos al editor de horarios."""
    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "activo": p.activo,
            "fecha_inicio": p.fecha_inicio.isoformat(),
            "fecha_fin": p.fecha_fin.isoformat(),
        }
        for p in sesion.scalars(
            select(models.PeriodoAcademico).order_by(models.PeriodoAcademico.fecha_inicio.desc())
        ).all()
    ]


def _validar_referencias(sesion: Session, horario: HorarioEntrada) -> None:
    """Confirma existencia de cada FK y que el titular sea docente."""
    if (
        sesion.get(models.Aula, horario.aula_id) is None
        or sesion.get(models.Materia, horario.materia_id) is None
        or sesion.get(models.PeriodoAcademico, horario.periodo_id) is None
    ):
        raise HTTPException(status_code=422, detail="Aula, materia o periodo inexistente")
    persona = sesion.get(models.Persona, horario.profesor_id)
    if persona is None or persona.rol.lower() not in {"profesor", "docente"}:
        raise HTTPException(status_code=422, detail="El profesor indicado no es una persona docente")
    if datetime.strptime(horario.hora_fin, "%H:%M") <= datetime.strptime(horario.hora_inicio, "%H:%M"):
        raise HTTPException(status_code=422, detail="La hora de fin debe ser posterior a la de inicio")


@router.get("/horarios")
def listar_horarios(
    sesion: Sesion,
    usuario: Consulta,
    aula_id: int | None = None,
    profesor_id: int | None = None,
    periodo_id: int | None = None,
) -> list[dict[str, Any]]:
    """Consulta bloques con filtros opcionales para la planificación."""
    consulta = select(models.Horario).order_by(models.Horario.dia_semana, models.Horario.hora_inicio)
    if aula_id:
        consulta = consulta.where(models.Horario.aula_id == aula_id)
    if profesor_id:
        consulta = consulta.where(models.Horario.profesor_id == profesor_id)
    if periodo_id:
        consulta = consulta.where(models.Horario.periodo_id == periodo_id)
    return [
        {
            "id": h.id,
            **{
                campo: getattr(h, campo)
                for campo in (
                    "aula_id",
                    "profesor_id",
                    "materia_id",
                    "dia_semana",
                    "hora_inicio",
                    "hora_fin",
                    "periodo_id",
                )
            },
        }
        for h in sesion.scalars(consulta).all()
    ]


@router.post("/horarios", status_code=201)
def crear_horario(datos: HorarioEntrada, sesion: Sesion, actor: Operador) -> dict[str, Any]:
    """Crea un bloque lectivo validado y conserva quién lo gestionó."""
    _validar_referencias(sesion, datos)
    horario = models.Horario(**datos.model_dump())
    sesion.add(horario)
    sesion.flush()
    _crear_auditoria(sesion, actor, "crear_horario", "horarios", horario.id)
    sesion.commit()
    return {"id": horario.id, **datos.model_dump()}


@router.put("/horarios/{horario_id}")
def actualizar_horario(horario_id: int, datos: HorarioEntrada, sesion: Sesion, actor: Operador) -> dict[str, Any]:
    """Reemplaza campos de horario después de validar todas sus relaciones."""
    horario = sesion.get(models.Horario, horario_id)
    if horario is None:
        raise HTTPException(status_code=404, detail="Horario no encontrado")
    _validar_referencias(sesion, datos)
    for clave, valor in datos.model_dump().items():
        setattr(horario, clave, valor)
    _crear_auditoria(sesion, actor, "actualizar_horario", "horarios", horario.id)
    sesion.commit()
    return {"id": horario.id, **datos.model_dump()}


@router.delete("/horarios/{horario_id}", status_code=204)
def eliminar_horario(horario_id: int, sesion: Sesion, actor: Operador) -> Response:
    """Elimina bloque no referenciado y deja registro de auditoría."""
    horario = sesion.get(models.Horario, horario_id)
    if horario is None:
        raise HTTPException(status_code=404, detail="Horario no encontrado")
    _crear_auditoria(sesion, actor, "eliminar_horario", "horarios", horario.id)
    sesion.delete(horario)
    try:
        sesion.commit()
    except IntegrityError as exc:
        sesion.rollback()
        raise HTTPException(status_code=409, detail="El horario ya está asociado a una sesión") from exc
    return Response(status_code=204)


@router.post("/horarios/importar", status_code=201)
async def importar_horarios(sesion: Sesion, actor: Operador, archivo: UploadFile = File(...)) -> dict[str, int]:
    """Carga CSV o XLSX con encabezados de campos HorarioEntrada."""
    contenido = await archivo.read(10 * 1024 * 1024 + 1)
    if len(contenido) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo supera 10 MiB")
    extension = (archivo.filename or "").lower().rsplit(".", 1)[-1]
    try:
        if extension == "csv":
            filas = list(csv.DictReader(io.StringIO(contenido.decode("utf-8-sig"))))
        elif extension == "xlsx":
            from openpyxl import load_workbook

            libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
            hoja = libro.active
            filas_crudas = hoja.iter_rows(values_only=True)
            encabezados = [str(valor) for valor in next(filas_crudas)]
            filas = [dict(zip(encabezados, fila)) for fila in filas_crudas]
            libro.close()
        else:
            raise HTTPException(status_code=415, detail="Use un archivo CSV o XLSX")
        if not filas or len(filas) > 5000:
            raise HTTPException(status_code=422, detail="El archivo debe contener entre 1 y 5000 horarios")
        nuevos = []
        for numero, fila in enumerate(filas, start=2):
            for campo in ("hora_inicio", "hora_fin"):
                valor_hora = fila.get(campo)
                if isinstance(valor_hora, Hora):
                    fila[campo] = valor_hora.strftime("%H:%M")
            datos = HorarioEntrada.model_validate(fila)
            _validar_referencias(sesion, datos)
            nuevos.append(models.Horario(**datos.model_dump()))
        sesion.add_all(nuevos)
        sesion.flush()
        _crear_auditoria(sesion, actor, "importar_horarios", "horarios", None)
        sesion.commit()
        return {"importados": len(nuevos)}
    except HTTPException:
        sesion.rollback()
        raise
    except (UnicodeDecodeError, ValueError, KeyError, StopIteration) as exc:
        sesion.rollback()
        raise HTTPException(status_code=422, detail=f"Archivo de horarios inválido: {exc}") from exc


@router.get("/reportes/marcaciones.csv")
def reporte_marcaciones_csv(
    sesion: Sesion,
    usuario: Consulta,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    aula_id: int | None = None,
    persona_id: int | None = None,
    materia_id: int | None = None,
) -> StreamingResponse:
    """Genera un reporte CSV de marcaciones dentro del rango elegido."""
    consulta = _consulta_marcaciones(sesion, desde, hasta, aula_id, persona_id, materia_id).order_by(
        models.Marcacion.fecha_hora
    )
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(
        ["id", "terminal_id", "user_id_terminal", "persona_id", "fecha_hora", "tipo", "metodo_verificacion"]
    )
    for m in sesion.scalars(consulta).all():
        escritor.writerow(
            [
                m.id,
                m.terminal_id,
                m.user_id_terminal,
                m.persona_id or "",
                m.fecha_hora.isoformat(),
                m.tipo.value,
                m.metodo_verificacion or "",
            ]
        )
    return StreamingResponse(
        iter(["\ufeff" + salida.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=marcaciones.csv"},
    )


@router.get("/reportes/marcaciones.pdf")
def reporte_marcaciones_pdf(
    sesion: Sesion,
    usuario: Consulta,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    aula_id: int | None = None,
    persona_id: int | None = None,
    materia_id: int | None = None,
) -> StreamingResponse:
    """Genera un PDF sencillo con las marcaciones del rango solicitado."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph

    consulta = _consulta_marcaciones(sesion, desde, hasta, aula_id, persona_id, materia_id).order_by(
        models.Marcacion.fecha_hora
    )
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(buffer, pagesize=landscape(A4), title="Reporte de marcaciones")
    estilo = getSampleStyleSheet()
    contenido: list[Any] = [Paragraph("Reporte de marcaciones biométricas", estilo["Title"])]
    filas = [["ID", "Terminal", "UID", "Persona", "Fecha y hora", "Tipo", "Verificación"]]
    filas.extend(
        [
            [
                str(m.id),
                str(m.terminal_id),
                str(m.user_id_terminal),
                str(m.persona_id or "—"),
                m.fecha_hora.isoformat(),
                m.tipo.value,
                m.metodo_verificacion or "—",
            ]
            for m in sesion.scalars(consulta).all()
        ]
    )
    tabla = Table(filas, repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#09258f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c7d2f2")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5fb")]),
            ]
        )
    )
    contenido.append(tabla)
    documento.build(contenido)
    buffer.seek(0)
    return StreamingResponse(
        buffer, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=marcaciones.pdf"}
    )


@router.get("/health")
def salud(sesion: Sesion) -> dict[str, str]:
    """Comprueba disponibilidad básica de PostgreSQL."""
    sesion.execute(select(1))
    return {"estado": "ok", "base_datos": "conectada"}
