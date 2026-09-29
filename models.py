"""Modelos SQLAlchemy de aulas, personas, terminales y marcaciones."""

from __future__ import annotations
import enum
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from gateway.base_datos import Base, SessionLocal as SessionLocal, engine as engine


def ahora_utc() -> datetime:
    """Devuelve una fecha UTC consciente de zona para persistencia."""
    return datetime.now(timezone.utc)


class RolSistema(str, enum.Enum):
    """Roles de autenticación de las cuentas web."""

    ADMIN = "admin"
    OPERADOR = "operador"
    CONSULTA = "consulta"


class RolEnum(str, enum.Enum):
    """Roles heredados de la demostración original."""

    ADMIN = "ADMIN"
    DOCENTE = "DOCENTE"
    LIMPIEZA = "LIMPIEZA"


class AulaState(str, enum.Enum):
    """Estados de uso de aula expuestos por el prototipo web."""

    DISPONIBLE = "DISPONIBLE"
    OCUPADA = "OCUPADA"
    EN_LIMPIEZA = "EN_LIMPIEZA"


class EstadoTerminal(str, enum.Enum):
    """Estados de conectividad de un terminal registrado."""

    DESCONECTADO = "desconectado"
    CONECTADO = "conectado"
    ERROR = "error"


class TipoMarcacion(str, enum.Enum):
    """Tipo normalizado de una marcación recibida."""

    ENTRADA = "entrada"
    SALIDA = "salida"
    DESCONOCIDO = "desconocido"


class Aula(Base):
    """Aula con estado y metadatos necesarios para terminales."""

    __tablename__ = "aulas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    estado: Mapped[AulaState] = mapped_column(
        Enum(AulaState, name="aula_state"), default=AulaState.DISPONIBLE, nullable=False
    )
    ocupante_actual_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    capacidad: Mapped[int | None] = mapped_column(Integer)
    piso: Mapped[str | None] = mapped_column(String(60))
    facultad: Mapped[str | None] = mapped_column(String(120))
    terminales: Mapped[list["Terminal"]] = relationship(back_populates="aula")
    ocupante_actual: Mapped["Usuario | None"] = relationship(foreign_keys=[ocupante_actual_id])


class Persona(Base):
    """Persona institucional a quien puede resolverse un user_id de terminal."""

    __tablename__ = "personas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombres: Mapped[str] = mapped_column(String(100), nullable=False)
    apellidos: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    codigo_institucional: Mapped[str | None] = mapped_column(String(40), unique=True)
    rol: Mapped[str] = mapped_column(String(30), default="administrativo", nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    credenciales: Mapped[list["UsuarioTerminal"]] = relationship(back_populates="persona")


class Terminal(Base):
    """Terminal biométrico asociado opcionalmente con un aula."""

    __tablename__ = "terminales"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    ip: Mapped[str] = mapped_column(String(255), nullable=False)
    puerto: Mapped[int] = mapped_column(Integer, default=4370, nullable=False)
    aula_id: Mapped[int | None] = mapped_column(ForeignKey("aulas.id"))
    estado: Mapped[EstadoTerminal] = mapped_column(
        Enum(EstadoTerminal, name="estado_terminal"), default=EstadoTerminal.DESCONECTADO, nullable=False
    )
    ultima_conexion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modo: Mapped[str] = mapped_column(String(20), default="simulado", nullable=False)
    aula: Mapped[Aula | None] = relationship(back_populates="terminales")
    usuarios: Mapped[list["UsuarioTerminal"]] = relationship(back_populates="terminal", cascade="all, delete-orphan")
    marcaciones: Mapped[list["Marcacion"]] = relationship(back_populates="terminal")


class UsuarioTerminal(Base):
    """Mapea UID local del terminal hacia una persona institucional."""

    __tablename__ = "usuarios_terminal"
    __table_args__ = (UniqueConstraint("terminal_id", "user_id_terminal", name="uq_usuario_terminal_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    persona_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"))
    terminal_id: Mapped[int] = mapped_column(ForeignKey("terminales.id", ondelete="CASCADE"), nullable=False)
    user_id_terminal: Mapped[int] = mapped_column(Integer, nullable=False)
    nombre_terminal: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    fecha_enrolamiento: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc, nullable=False)
    persona: Mapped[Persona | None] = relationship(back_populates="credenciales")
    terminal: Mapped[Terminal] = relationship(back_populates="usuarios")


class Marcacion(Base):
    """Marcación persistida con carga cruda e idempotencia por terminal."""

    __tablename__ = "marcaciones"
    __table_args__ = (
        UniqueConstraint("terminal_id", "user_id_terminal", "fecha_hora", name="uq_marcacion_terminal_usuario_fecha"),
        Index("ix_marcaciones_fecha_hora", "fecha_hora"),
        Index("ix_marcaciones_terminal_fecha", "terminal_id", "fecha_hora"),
        Index("ix_marcaciones_persona_fecha", "persona_id", "fecha_hora"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    terminal_id: Mapped[int] = mapped_column(ForeignKey("terminales.id"), nullable=False)
    user_id_terminal: Mapped[int] = mapped_column(Integer, nullable=False)
    persona_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"))
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    tipo: Mapped[TipoMarcacion] = mapped_column(
        Enum(TipoMarcacion, name="tipo_marcacion"), default=TipoMarcacion.DESCONOCIDO, nullable=False
    )
    metodo_verificacion: Mapped[str | None] = mapped_column(String(40))
    crudo: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    procesada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    terminal: Mapped[Terminal] = relationship(back_populates="marcaciones")


class UsuarioSistema(Base):
    """Cuenta web con contraseña guardada como hash y rol de acceso."""

    __tablename__ = "usuarios_sistema"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre_usuario: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    nombre_completo: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    rol_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="usuario", cascade="all, delete-orphan")
    rol: Mapped["Rol"] = relationship()


class Rol(Base):
    """Catálogo de permisos administrativos de la plataforma."""

    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    descripcion: Mapped[str] = mapped_column(String(160), default="", nullable=False)


class RefreshToken(Base):
    """Refresh token de un solo uso, almacenado con hash revocable."""

    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios_sistema.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    vence_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revocado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    usuario: Mapped[UsuarioSistema] = relationship(back_populates="refresh_tokens")


class Usuario(Base):
    """Cuenta del prototipo anterior conservada para compatibilidad."""

    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    rol: Mapped[RolEnum] = mapped_column(Enum(RolEnum, name="rol_heredado"), nullable=False)
    pin_biometrico: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    marcaciones: Mapped[list["MarcacionesLog"]] = relationship(back_populates="usuario")


class MarcacionesLog(Base):
    """Historial del prototipo anterior preservado durante migración."""

    __tablename__ = "marcaciones_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    aula_id: Mapped[int | None] = mapped_column(ForeignKey("aulas.id"))
    tipo_evento: Mapped[str] = mapped_column(String(30), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc, nullable=False)
    usuario: Mapped[Usuario | None] = relationship(back_populates="marcaciones")


def create_tables() -> None:
    """Compatibilidad temporal; el esquema nuevo se administra con Alembic."""
    Base.metadata.create_all(bind=engine)


class Auditoria(Base):
    """Acción de plataforma asociada a usuario y entidad afectada."""

    __tablename__ = "auditoria"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_sistema_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios_sistema.id"))
    accion: Mapped[str] = mapped_column(String(160), nullable=False)
    entidad: Mapped[str] = mapped_column(String(100), nullable=False)
    entidad_id: Mapped[str | None] = mapped_column(String(100))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    detalle: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AlertaSistema(Base):
    """Alerta operativa de desconexión o recuperación de un terminal."""

    __tablename__ = "alertas_sistema"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    terminal_id: Mapped[int | None] = mapped_column(ForeignKey("terminales.id"))
    tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    detalle: Mapped[str] = mapped_column(String(500), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc, nullable=False)
    resuelta: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Materia(Base):
    """Materia impartida en un periodo académico."""

    __tablename__ = "materias"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(160), nullable=False)
    codigo: Mapped[str | None] = mapped_column(String(40), unique=True)


class PeriodoAcademico(Base):
    """Periodo lectivo que agrupa horarios y sesiones de clase."""

    __tablename__ = "periodos_academicos"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    fecha_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fecha_fin: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Horario(Base):
    """Bloque semanal de materia, docente y aula."""

    __tablename__ = "horarios"
    __table_args__ = (Index("ix_horarios_aula_dia_horas", "aula_id", "dia_semana", "hora_inicio", "hora_fin"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    aula_id: Mapped[int] = mapped_column(ForeignKey("aulas.id"), nullable=False)
    profesor_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), nullable=False)
    materia_id: Mapped[int] = mapped_column(ForeignKey("materias.id"), nullable=False)
    dia_semana: Mapped[int] = mapped_column(Integer, nullable=False)
    hora_inicio: Mapped[str] = mapped_column(String(5), nullable=False)
    hora_fin: Mapped[str] = mapped_column(String(5), nullable=False)
    periodo_id: Mapped[int] = mapped_column(ForeignKey("periodos_academicos.id"), nullable=False)


class SesionClase(Base):
    """Sesión real asociada a un horario cuando pueda resolverse."""

    __tablename__ = "sesiones_clase"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    horario_id: Mapped[int | None] = mapped_column(ForeignKey("horarios.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hora_real_inicio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hora_real_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    profesor_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"))
    aula_id: Mapped[int | None] = mapped_column(ForeignKey("aulas.id"))
    origen: Mapped[str] = mapped_column(String(20), default="automatica", nullable=False)
    estado: Mapped[str] = mapped_column(String(30), default="sin_horario", nullable=False)
