"""Carga un conjunto pequeño de aulas, docentes y horarios de demostración."""

from __future__ import annotations
import logging
import os
from datetime import datetime, timezone
from gateway.base_datos import SessionLocal
from models import Aula, Horario, Materia, PeriodoAcademico, Persona, Terminal, UsuarioTerminal

logger = logging.getLogger(__name__)


def cargar() -> None:
    """Inserta ejemplos solo cuando APP_ENV=development."""
    if os.getenv("APP_ENV", "production").lower() != "development":
        logger.warning("APP_ENV no es development; se omitió la carga de datos de ejemplo")
        return
    sesion = SessionLocal()
    try:
        aula = sesion.query(Aula).filter_by(nombre="Aula 101").one_or_none()
        if aula is None:
            aula = Aula(nombre="Aula 101", capacidad=40, piso="Piso 1", facultad="Facultad de Ingeniería")
            sesion.add(aula)
            sesion.flush()
        terminal = sesion.query(Terminal).filter_by(nombre="Terminal Aula 101").one_or_none()
        if terminal is None:
            terminal = Terminal(nombre="Terminal Aula 101", ip="127.0.0.1", aula_id=aula.id, modo="simulado")
            sesion.add(terminal)
            sesion.flush()
        profesor = sesion.query(Persona).filter_by(codigo_institucional="1045").one_or_none()
        if profesor is None:
            profesor = Persona(nombres="Juan", apellidos="Pérez", codigo_institucional="1045", rol="profesor")
            sesion.add(profesor)
            sesion.flush()
        vinculacion = (
            sesion.query(UsuarioTerminal).filter_by(terminal_id=terminal.id, user_id_terminal=1045).one_or_none()
        )
        if vinculacion is None:
            sesion.add(
                UsuarioTerminal(
                    terminal_id=terminal.id, user_id_terminal=1045, persona_id=profesor.id, nombre_terminal="Juan Pérez"
                )
            )
        materia = sesion.query(Materia).filter_by(codigo="TEL-101").one_or_none()
        if materia is None:
            materia = Materia(codigo="TEL-101", nombre="Sistemas de Telecomunicaciones")
            sesion.add(materia)
            sesion.flush()
        periodo = sesion.query(PeriodoAcademico).filter_by(nombre="2026-2 demo").one_or_none()
        if periodo is None:
            periodo = PeriodoAcademico(
                nombre="2026-2 demo",
                fecha_inicio=datetime(2026, 9, 1, tzinfo=timezone.utc),
                fecha_fin=datetime(2027, 2, 28, tzinfo=timezone.utc),
            )
            sesion.add(periodo)
            sesion.flush()
        horario = (
            sesion.query(Horario)
            .filter_by(
                aula_id=aula.id, profesor_id=profesor.id, materia_id=materia.id, periodo_id=periodo.id, dia_semana=0
            )
            .one_or_none()
        )
        if horario is None:
            sesion.add(
                Horario(
                    aula_id=aula.id,
                    profesor_id=profesor.id,
                    materia_id=materia.id,
                    periodo_id=periodo.id,
                    dia_semana=0,
                    hora_inicio="08:00",
                    hora_fin="10:00",
                )
            )
        sesion.commit()
        print(
            "Semilla cargada: Aula 101, Terminal Aula 101, Juan Pérez, Sistemas de Telecomunicaciones y horario de ejemplo."
        )
    except Exception:
        sesion.rollback()
        raise
    finally:
        sesion.close()


if __name__ == "__main__":
    cargar()
