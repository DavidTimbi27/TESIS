"""Pruebas unitarias del resolutor de horarios y sesiones académicas."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from gateway.base_datos import SessionLocal
from gateway.servicios.resolutor_clase import EstadoResolucion, ResolutorDeClase
from models import (
    AlertaSistema,
    Aula,
    Horario,
    Marcacion,
    Materia,
    PeriodoAcademico,
    Persona,
    SesionClase,
    Terminal,
    TipoMarcacion,
)


@pytest.fixture
def sesion():
    """Usa una transacción aislada en PostgreSQL de pruebas."""
    unidad = SessionLocal()
    transaccion = unidad.begin()
    try:
        yield unidad
    finally:
        transaccion.rollback()
        unidad.close()


def _preparar(sesion, rol="profesor", aula_nombre="Aula 101"):
    """Crea persona, aula, terminal, materia, periodo y un horario base."""
    persona = Persona(nombres="Ana", apellidos="Pérez", rol=rol)
    aula = Aula(nombre=aula_nombre)
    materia = Materia(nombre="Telecomunicaciones")
    periodo = PeriodoAcademico(
        nombre="Periodo pruebas",
        fecha_inicio=datetime(2026, 1, 1, tzinfo=timezone.utc),
        fecha_fin=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    sesion.add_all([persona, aula, materia, periodo])
    sesion.flush()
    terminal = Terminal(nombre=f"Terminal {aula_nombre}", ip="127.0.0.1", aula_id=aula.id, modo="simulado")
    sesion.add(terminal)
    sesion.flush()
    horario = Horario(
        aula_id=aula.id,
        profesor_id=persona.id,
        materia_id=materia.id,
        periodo_id=periodo.id,
        dia_semana=0,
        hora_inicio="08:00",
        hora_fin="10:00",
    )
    sesion.add(horario)
    sesion.flush()
    return persona, aula, terminal, materia, periodo, horario


def _marcacion(sesion, persona, terminal, hora="2026-09-28T08:00:00-05:00"):
    """Guarda un evento de prueba asociado a persona y terminal."""
    evento = Marcacion(
        terminal_id=terminal.id,
        user_id_terminal=1045,
        persona_id=persona.id,
        fecha_hora=datetime.fromisoformat(hora),
        tipo=TipoMarcacion.ENTRADA,
        crudo={},
    )
    sesion.add(evento)
    sesion.flush()
    return evento


def test_coincidencia_exacta_resuelve_bloque_y_materia(sesion):
    """Una marcación al inicio exacto se asigna a su único horario."""
    persona, _, terminal, _, _, horario = _preparar(sesion)
    resultado = ResolutorDeClase().resolver(sesion, _marcacion(sesion, persona, terminal))
    clase = sesion.get(SesionClase, resultado.sesion_clase_id)
    assert resultado.estado == EstadoResolucion.RESUELTA
    assert resultado.horario_id == horario.id
    assert clase.hora_real_inicio.hour == 8


def test_aplica_tolerancia_en_minutos_antes_del_bloque(sesion):
    """Una llegada diez minutos antes coincide con tolerancia de quince."""
    persona, _, terminal, _, _, horario = _preparar(sesion)
    evento = _marcacion(sesion, persona, terminal, "2026-09-28T07:50:00-05:00")
    resultado = ResolutorDeClase(tolerancia_minutos=15).resolver(sesion, evento)
    assert resultado.estado == EstadoResolucion.RESUELTA
    assert resultado.horario_id == horario.id


def test_profesor_puede_dictar_materias_en_aulas_distintas_el_mismo_dia(sesion):
    """La búsqueda usa también el aula y elige el bloque de esa ubicación."""
    persona, _, terminal, _, periodo, _ = _preparar(sesion)
    aula_dos = Aula(nombre="Aula 202")
    materia_dos = Materia(nombre="Redes")
    sesion.add_all([aula_dos, materia_dos])
    sesion.flush()
    terminal_dos = Terminal(nombre="Terminal Aula 202", ip="127.0.0.2", aula_id=aula_dos.id, modo="simulado")
    sesion.add(terminal_dos)
    sesion.flush()
    horario_dos = Horario(
        aula_id=aula_dos.id,
        profesor_id=persona.id,
        materia_id=materia_dos.id,
        periodo_id=periodo.id,
        dia_semana=0,
        hora_inicio="08:00",
        hora_fin="10:00",
    )
    sesion.add(horario_dos)
    sesion.flush()
    resultado = ResolutorDeClase().resolver(sesion, _marcacion(sesion, persona, terminal_dos))
    assert resultado.estado == EstadoResolucion.RESUELTA
    assert resultado.horario_id == horario_dos.id


def test_solapamiento_aplica_regla_determinista_y_crea_alerta(sesion):
    """Ante bloques iguales, el ID menor gana y se registra la ambigüedad."""
    persona, _, terminal, materia, periodo, primero = _preparar(sesion)
    segundo = Horario(
        aula_id=primero.aula_id,
        profesor_id=persona.id,
        materia_id=materia.id,
        periodo_id=periodo.id,
        dia_semana=0,
        hora_inicio="08:00",
        hora_fin="10:00",
    )
    sesion.add(segundo)
    sesion.flush()
    resultado = ResolutorDeClase().resolver(sesion, _marcacion(sesion, persona, terminal))
    sesion.flush()
    alerta = sesion.execute(select(AlertaSistema).where(AlertaSistema.tipo == "horario_ambiguo")).scalar_one()
    assert resultado.estado == EstadoResolucion.AMBIGUA
    assert resultado.horario_id == min(primero.id, segundo.id)
    assert alerta.id is not None


def test_sin_horario_guarda_marcacion_sesion_y_alerta(sesion):
    """La falta de bloque no descarta la marcación ni omite la alerta."""
    persona, _, terminal, _, _, _ = _preparar(sesion)
    evento = _marcacion(sesion, persona, terminal, "2026-09-28T14:00:00-05:00")
    resultado = ResolutorDeClase().resolver(sesion, evento)
    assert resultado.estado == EstadoResolucion.SIN_HORARIO
    assert evento.id is not None and evento.procesada
    assert sesion.get(SesionClase, resultado.sesion_clase_id).estado == "sin_horario"
    sesion.flush()
    assert sesion.execute(select(AlertaSistema).where(AlertaSistema.tipo == "profesor_sin_horario")).scalar_one()


def test_marcacion_de_no_profesor_no_crea_sesion(sesion):
    """La marcación de estudiante se conserva sin asignar materia ni sesión."""
    persona, _, terminal, _, _, _ = _preparar(sesion, rol="estudiante")
    evento = _marcacion(sesion, persona, terminal)
    resultado = ResolutorDeClase().resolver(sesion, evento)
    assert resultado.estado == EstadoResolucion.NO_ES_PROFESOR
    assert evento.id is not None and evento.procesada
    assert sesion.execute(select(SesionClase)).scalars().all() == []
