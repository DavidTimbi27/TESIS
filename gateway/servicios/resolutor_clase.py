"""Resolución determinista de marcaciones académicas contra horarios."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import Enum
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import AlertaSistema, Aula, Horario, Marcacion, PeriodoAcademico, Persona, SesionClase, Terminal

ZONA_ACADEMICA = ZoneInfo("America/Guayaquil")


class EstadoResolucion(str, Enum):
    """Resultados posibles de la búsqueda de clase para una marcación."""

    RESUELTA = "resuelta"
    AMBIGUA = "ambigua"
    SIN_HORARIO = "sin_horario"
    NO_ES_PROFESOR = "no_es_profesor"
    PERSONA_NO_RESUELTA = "persona_no_resuelta"
    SIN_AULA = "sin_aula"


@dataclass(frozen=True)
class ResultadoResolucion:
    """Resultado explicable de la decisión del resolutor."""

    estado: EstadoResolucion
    horario_id: int | None
    sesion_clase_id: int | None
    candidatos: tuple[int, ...] = ()


class ResolutorDeClase:
    """Relaciona marcaciones de profesores con bloques académicos vigentes."""

    def __init__(self, tolerancia_minutos: int = 15) -> None:
        """Configura una tolerancia no negativa alrededor del bloque horario."""
        if tolerancia_minutos < 0:
            raise ValueError("La tolerancia de horario no puede ser negativa")
        self.tolerancia = timedelta(minutes=tolerancia_minutos)

    def resolver(self, sesion: Session, marcacion: Marcacion) -> ResultadoResolucion:
        """Crea o actualiza una sesión, conservando siempre la marcación."""
        if marcacion.persona_id is None:
            self._alertar(sesion, marcacion, "persona_no_resuelta", "No se encontró persona asociada al UID biométrico")
            marcacion.procesada = True
            return ResultadoResolucion(EstadoResolucion.PERSONA_NO_RESUELTA, None, None)

        persona = sesion.get(Persona, marcacion.persona_id)
        if persona is None:
            self._alertar(sesion, marcacion, "persona_no_resuelta", "La persona asociada a la marcación ya no existe")
            marcacion.procesada = True
            return ResultadoResolucion(EstadoResolucion.PERSONA_NO_RESUELTA, None, None)
        if persona.rol.strip().lower() not in {"profesor", "docente"}:
            marcacion.procesada = True
            return ResultadoResolucion(EstadoResolucion.NO_ES_PROFESOR, None, None)

        terminal = sesion.get(Terminal, marcacion.terminal_id)
        aula_id = terminal.aula_id if terminal else None
        if aula_id is None or sesion.get(Aula, aula_id) is None:
            self._alertar(sesion, marcacion, "marcacion_sin_aula", "No se pudo determinar el aula del terminal")
            marcacion.procesada = True
            return ResultadoResolucion(EstadoResolucion.SIN_AULA, None, None)

        instante = self._fecha_local(marcacion.fecha_hora)
        candidatos = self._buscar_candidatos(sesion, persona.id, aula_id, instante)
        if not candidatos:
            clase = self._obtener_o_crear_sesion(sesion, None, instante, persona.id, aula_id, "sin_horario")
            if marcacion.tipo.value == "salida":
                clase.hora_real_fin = instante
                clase.estado = "sin_horario_finalizada"
            elif clase.hora_real_inicio is None:
                clase.hora_real_inicio = instante
            self._alertar(
                sesion, marcacion, "profesor_sin_horario", "Marcación guardada sin bloque de horario coincidente"
            )
            marcacion.procesada = True
            return ResultadoResolucion(EstadoResolucion.SIN_HORARIO, None, clase.id)

        # Desempate documentado: menor distancia al bloque nominal; luego hora más temprana; luego ID menor.
        ordenados = sorted(
            candidatos, key=lambda horario: (self._distancia(horario, instante), horario.hora_inicio, horario.id)
        )
        elegido = ordenados[0]
        ambiguo = len(ordenados) > 1
        estado = "ambiguo" if ambiguo else "en_curso"
        clase = self._obtener_o_crear_sesion(sesion, elegido.id, instante, persona.id, aula_id, estado)
        if marcacion.tipo.value == "salida":
            clase.hora_real_fin = instante
            clase.estado = "finalizada_ambigua" if ambiguo else "finalizada"
        elif clase.hora_real_inicio is None or instante < clase.hora_real_inicio:
            clase.hora_real_inicio = instante
        if ambiguo:
            self._alertar(
                sesion,
                marcacion,
                "horario_ambiguo",
                f"Bloques solapados {', '.join(str(item.id) for item in ordenados)}; se eligió {elegido.id}",
            )
        marcacion.procesada = True
        return ResultadoResolucion(
            EstadoResolucion.AMBIGUA if ambiguo else EstadoResolucion.RESUELTA,
            elegido.id,
            clase.id,
            tuple(item.id for item in ordenados),
        )

    def _buscar_candidatos(self, sesion: Session, profesor_id: int, aula_id: int, instante: datetime) -> list[Horario]:
        """Filtra horarios por persona, aula, día y vigencia del periodo."""
        dia = instante.weekday()
        periodos = (
            sesion.execute(
                select(PeriodoAcademico.id).where(
                    PeriodoAcademico.activo.is_(True),
                    PeriodoAcademico.fecha_inicio <= instante,
                    PeriodoAcademico.fecha_fin >= instante,
                )
            )
            .scalars()
            .all()
        )
        if not periodos:
            return []
        horarios = (
            sesion.execute(
                select(Horario).where(
                    Horario.profesor_id == profesor_id,
                    Horario.aula_id == aula_id,
                    Horario.dia_semana == dia,
                    Horario.periodo_id.in_(periodos),
                )
            )
            .scalars()
            .all()
        )
        return [horario for horario in horarios if self._dentro_de_tolerancia(horario, instante)]

    def _dentro_de_tolerancia(self, horario: Horario, instante: datetime) -> bool:
        """Comprueba el bloque expandido por la tolerancia configurada."""
        inicio = datetime.combine(instante.date(), time.fromisoformat(horario.hora_inicio))
        fin = datetime.combine(instante.date(), time.fromisoformat(horario.hora_fin))
        local = instante.replace(tzinfo=None)
        return inicio - self.tolerancia <= local <= fin + self.tolerancia

    def _distancia(self, horario: Horario, instante: datetime) -> int:
        """Mide minutos fuera del intervalo nominal para desempates."""
        inicio = datetime.combine(instante.date(), time.fromisoformat(horario.hora_inicio))
        fin = datetime.combine(instante.date(), time.fromisoformat(horario.hora_fin))
        local = instante.replace(tzinfo=None)
        if local < inicio:
            return int((inicio - local).total_seconds() // 60)
        if local > fin:
            return int((local - fin).total_seconds() // 60)
        return 0

    def _obtener_o_crear_sesion(
        self, sesion: Session, horario_id: int | None, instante: datetime, profesor_id: int, aula_id: int, estado: str
    ) -> SesionClase:
        """Actualiza la clase de la fecha/bloque o la crea si aún no existe."""
        dia = instante.replace(hour=0, minute=0, second=0, microsecond=0)
        consulta = select(SesionClase).where(
            SesionClase.fecha == dia, SesionClase.profesor_id == profesor_id, SesionClase.aula_id == aula_id
        )
        consulta = (
            consulta.where(SesionClase.horario_id.is_(None))
            if horario_id is None
            else consulta.where(SesionClase.horario_id == horario_id)
        )
        clase = sesion.execute(consulta.order_by(SesionClase.id).limit(1)).scalar_one_or_none()
        if clase is None:
            clase = SesionClase(
                horario_id=horario_id,
                fecha=dia,
                profesor_id=profesor_id,
                aula_id=aula_id,
                origen="automatica",
                estado=estado,
            )
            sesion.add(clase)
            sesion.flush()
        elif estado == "ambiguo":
            clase.estado = estado
        return clase

    @staticmethod
    def _fecha_local(fecha_hora: datetime) -> datetime:
        """Interpreta la fecha en zona local del servidor para día de semana."""
        if fecha_hora.tzinfo is None:
            fecha_hora = fecha_hora.replace(tzinfo=ZONA_ACADEMICA)
        return fecha_hora.astimezone(ZONA_ACADEMICA)

    @staticmethod
    def _alertar(sesion: Session, marcacion: Marcacion, tipo: str, detalle: str) -> None:
        """Asocia una alerta revisable a la misma transacción de la marcación."""
        sesion.add(
            AlertaSistema(terminal_id=marcacion.terminal_id, tipo=tipo, detalle=f"Marcación {marcacion.id}: {detalle}")
        )
