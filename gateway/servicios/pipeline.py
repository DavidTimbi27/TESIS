"""Pipeline común para normalizar e insertar marcaciones idempotentes."""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Callable
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from models import Marcacion, TipoMarcacion, UsuarioTerminal


class PipelineMarcaciones:
    """Valida, resuelve identidad, persiste y publica marcaciones capturadas."""

    def __init__(
        self,
        fabrica_sesion: Callable[[], Session],
        notificar: Callable[[dict[str, Any]], None] | None = None,
        resolutor: Any | None = None,
    ) -> None:
        """Inyecta fábrica de sesión y notificador opcional para el frontend."""
        self.fabrica_sesion, self.notificar, self.resolutor = fabrica_sesion, notificar, resolutor

    def procesar(self, terminal_id: int, evento: dict[str, Any]) -> bool:
        """Normaliza y guarda un evento; retorna False si ya estaba procesado."""
        user_id = int(evento["user_id"])
        fecha = evento.get("timestamp") or datetime.now(timezone.utc)
        if isinstance(fecha, str):
            fecha = datetime.fromisoformat(fecha)
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        tipo_crudo = str(evento.get("tipo", evento.get("punch", ""))).lower()
        tipo = (
            TipoMarcacion.ENTRADA
            if tipo_crudo in {"entrada", "0"}
            else TipoMarcacion.SALIDA
            if tipo_crudo in {"salida", "1"}
            else TipoMarcacion.DESCONOCIDO
        )
        sesion = self.fabrica_sesion()
        try:
            vinculo = (
                sesion.query(UsuarioTerminal).filter_by(terminal_id=terminal_id, user_id_terminal=user_id).one_or_none()
            )
            metodo = evento.get("metodo_verificacion", evento.get("status"))
            stmt = (
                insert(Marcacion)
                .values(
                    terminal_id=terminal_id,
                    user_id_terminal=user_id,
                    persona_id=vinculo.persona_id if vinculo else None,
                    fecha_hora=fecha,
                    tipo=tipo,
                    metodo_verificacion=str(metodo) if metodo is not None else None,
                    crudo={k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in evento.items()},
                    procesada=False,
                )
                .on_conflict_do_nothing(constraint="uq_marcacion_terminal_usuario_fecha")
                .returning(Marcacion.id)
            )
            identificador = sesion.execute(stmt).scalar_one_or_none()
            resultado_clase = None
            if identificador is not None and self.resolutor is not None:
                marcacion = sesion.get(Marcacion, identificador)
                resultado_clase = self.resolutor.resolver(sesion, marcacion)
            sesion.commit()
            if identificador and self.notificar:
                self.notificar(
                    {
                        "tipo": "marcacion",
                        "id": identificador,
                        "terminal_id": terminal_id,
                        "user_id_terminal": user_id,
                        "persona_id": vinculo.persona_id if vinculo else None,
                        "fecha_hora": fecha.isoformat(),
                        "tipo_marcacion": tipo.value,
                        "resolucion_clase": resultado_clase.estado.value if resultado_clase else None,
                    }
                )
            return identificador is not None
        except Exception:
            sesion.rollback()
            raise
        finally:
            sesion.close()
