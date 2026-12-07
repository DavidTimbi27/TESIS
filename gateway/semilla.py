"""Carga un conjunto pequeño de aulas, docentes y horarios de demostración."""

from __future__ import annotations
import csv
import hashlib
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import TypedDict
from gateway.base_datos import SessionLocal
from models import Aula, AulaState, Horario, Materia, PeriodoAcademico, Persona, Terminal, UsuarioTerminal

logger = logging.getLogger(__name__)

ARCHIVO_HORARIOS_PISO3 = Path(__file__).resolve().parent.parent / "datos" / "horarios_piso3_bloqueB.csv"
PERIODO_HORARIOS_PISO3 = "2026-2 provisional - Bloque B piso 3"


class FilaHorarioPiso3(TypedDict):
    aula_id: int
    dia_semana: int
    hora_inicio: str
    hora_fin: str
    carrera: str
    ciclo: str
    paralelo: str
    materia: str
    tipo_actividad: str
    docente: str


def _codigo_importado(prefijo: str, *partes: str) -> str:
    """Genera claves deterministas para reutilizar docentes y materias al reimportar."""
    identidad = "\x1f".join(parte.strip().casefold() for parte in partes)
    return f"{prefijo}-{hashlib.sha256(identidad.encode('utf-8')).hexdigest()[:16]}"


def cargar_horarios_piso3() -> dict[str, int]:
    """Carga idempotentemente el horario provisional del bloque B del piso 3."""
    if os.getenv("APP_ENV", "production").lower() != "development":
        logger.info("APP_ENV no es development; se omitió la carga de horarios provisionales")
        return {"aulas": 0, "horarios": 0, "actualizados": 0}
    if not ARCHIVO_HORARIOS_PISO3.is_file():
        raise FileNotFoundError(f"No existe el archivo de horarios: {ARCHIVO_HORARIOS_PISO3}")

    with ARCHIVO_HORARIOS_PISO3.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo)
        columnas = set(lector.fieldnames or ())
        requeridas = {
            "carrera",
            "ciclo",
            "paralelo",
            "dia_numero",
            "hora_inicio",
            "hora_fin",
            "aula",
            "capacidad",
            "materia",
            "tipo_actividad",
            "docente",
        }
        faltantes = requeridas - columnas
        if faltantes:
            raise ValueError(f"Faltan columnas requeridas en el CSV: {', '.join(sorted(faltantes))}")
        filas = list(lector)
    if not filas:
        raise ValueError("El CSV de horarios no contiene registros")

    filas_validadas: list[FilaHorarioPiso3] = []
    capacidades: dict[int, int] = {}
    claves_horario: set[tuple[int, int, str, str]] = set()
    for numero, fila_cruda in enumerate(filas, start=2):
        codigo_aula = (fila_cruda.get("aula") or "").strip()
        if not re.fullmatch(r"3-0[1-9]", codigo_aula):
            raise ValueError(f"Aula inválida en la fila {numero}: {codigo_aula!r}")
        aula_id = int(codigo_aula.replace("-", ""))
        dia_numero = int((fila_cruda.get("dia_numero") or "").strip())
        if dia_numero not in range(1, 8):
            raise ValueError(f"Día inválido en la fila {numero}: {dia_numero}")
        hora_inicio = (fila_cruda.get("hora_inicio") or "").strip()
        hora_fin = (fila_cruda.get("hora_fin") or "").strip()
        inicio = datetime.strptime(hora_inicio, "%H:%M")
        fin = datetime.strptime(hora_fin, "%H:%M")
        if fin <= inicio:
            raise ValueError(f"La hora de fin debe ser posterior al inicio en la fila {numero}")
        materia = (fila_cruda.get("materia") or "").strip()
        carrera = (fila_cruda.get("carrera") or "").strip()
        ciclo = (fila_cruda.get("ciclo") or "").strip()
        paralelo = (fila_cruda.get("paralelo") or "").strip()
        tipo_actividad = (fila_cruda.get("tipo_actividad") or "").strip()
        if not all((materia, carrera, ciclo, paralelo)):
            raise ValueError(f"Faltan datos de materia/carrera en la fila {numero}")
        capacidad_texto = (fila_cruda.get("capacidad") or "").strip()
        if capacidad_texto:
            capacidad = int(capacidad_texto)
            if capacidad < 1:
                raise ValueError(f"Capacidad inválida en la fila {numero}: {capacidad}")
            anterior = capacidades.setdefault(aula_id, capacidad)
            if anterior != capacidad:
                raise ValueError(f"Capacidades distintas para el aula {codigo_aula}")
        clave = (aula_id, dia_numero - 1, hora_inicio, hora_fin)
        if clave in claves_horario:
            raise ValueError(f"Horario duplicado para aula/día/hora en la fila {numero}")
        claves_horario.add(clave)
        docente = (fila_cruda.get("docente") or "").strip() or "Docente sin asignar"
        filas_validadas.append(
            FilaHorarioPiso3(
                aula_id=aula_id,
                dia_semana=dia_numero - 1,
                hora_inicio=hora_inicio,
                hora_fin=hora_fin,
                carrera=carrera,
                ciclo=ciclo,
                paralelo=paralelo,
                materia=materia,
                tipo_actividad=tipo_actividad,
                docente=docente,
            )
        )

    sesion = SessionLocal()
    try:
        periodo = sesion.query(PeriodoAcademico).filter_by(nombre=PERIODO_HORARIOS_PISO3).one_or_none()
        if periodo is None:
            periodo = PeriodoAcademico(
                nombre=PERIODO_HORARIOS_PISO3,
                fecha_inicio=datetime(2026, 9, 1, tzinfo=timezone.utc),
                fecha_fin=datetime(2027, 2, 28, tzinfo=timezone.utc),
                activo=True,
            )
            sesion.add(periodo)
            sesion.flush()
        for aula_id in range(301, 310):
            aula = sesion.get(Aula, aula_id)
            if aula is None:
                aula = Aula(id=aula_id, nombre=f"Aula {aula_id}", estado=AulaState.DISPONIBLE)
                sesion.add(aula)
            aula.nombre = f"Aula {aula_id}"
            aula.piso = "Piso 3"
            aula.facultad = "Facultad de Ingeniería"
            if aula_id in capacidades:
                aula.capacidad = capacidades[aula_id]

        sesiones_existentes = sesion.query(Horario).filter_by(periodo_id=periodo.id).all()
        por_horario = {
            (h.aula_id, h.dia_semana, h.hora_inicio, h.hora_fin): h
            for h in sesiones_existentes
        }
        docentes: dict[str, Persona] = {}
        materias: dict[str, Materia] = {}
        insertados = 0
        actualizados = 0
        for fila_validada in filas_validadas:
            carrera = fila_validada["carrera"]
            ciclo = fila_validada["ciclo"]
            paralelo = fila_validada["paralelo"]
            nombre_docente = fila_validada["docente"]
            codigo_docente = _codigo_importado("PB3-D", nombre_docente)
            docente = docentes.get(codigo_docente)
            if docente is None:
                docente = (
                    sesion.query(Persona)
                    .filter_by(codigo_institucional=codigo_docente)
                    .one_or_none()
                )
                if docente is None:
                    docente = Persona(
                        nombres=nombre_docente,
                        apellidos="",
                        codigo_institucional=codigo_docente,
                        rol="docente",
                    )
                    sesion.add(docente)
                    sesion.flush()
                docentes[codigo_docente] = docente

            nombre_materia = fila_validada["materia"]
            tipo_actividad = fila_validada["tipo_actividad"]
            codigo_materia = _codigo_importado(
                "PB3-M", carrera, ciclo, paralelo, nombre_materia, tipo_actividad
            )
            materia = materias.get(codigo_materia)
            if materia is None:
                materia = sesion.query(Materia).filter_by(codigo=codigo_materia).one_or_none()
                nombre_visible_materia = nombre_materia
                if tipo_actividad and tipo_actividad.casefold() not in nombre_materia.casefold():
                    nombre_visible_materia = f"{nombre_materia} - {tipo_actividad}"
                nombre_visible = (
                    f"{nombre_visible_materia} ({carrera}, ciclo {ciclo}, paralelo {paralelo})"
                )
                if materia is None:
                    materia = Materia(codigo=codigo_materia, nombre=nombre_visible)
                    sesion.add(materia)
                    sesion.flush()
                else:
                    materia.nombre = nombre_visible
                materias[codigo_materia] = materia

            clave = (
                fila_validada["aula_id"],
                fila_validada["dia_semana"],
                fila_validada["hora_inicio"],
                fila_validada["hora_fin"],
            )
            horario = por_horario.get(clave)
            if horario is None:
                horario = Horario(
                    aula_id=clave[0],
                    dia_semana=clave[1],
                    hora_inicio=clave[2],
                    hora_fin=clave[3],
                    periodo_id=periodo.id,
                    profesor_id=docente.id,
                    materia_id=materia.id,
                )
                sesion.add(horario)
                por_horario[clave] = horario
                insertados += 1
            else:
                horario.profesor_id = docente.id
                horario.materia_id = materia.id
                actualizados += 1
        sesion.commit()
        resultado = {"aulas": 9, "horarios": insertados, "actualizados": actualizados}
        logger.info("Carga de horarios de piso 3 completada: %s", resultado)
        return resultado
    except Exception:
        sesion.rollback()
        raise
    finally:
        sesion.close()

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
