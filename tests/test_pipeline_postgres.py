"""Prueba de integración idempotente que debe ejecutarse contra PostgreSQL."""

import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from gateway.servicios.pipeline import PipelineMarcaciones
from models import Aula, EstadoTerminal, Persona, Terminal, UsuarioTerminal

URL_PRUEBAS = os.environ["TEST_DATABASE_URL"]
motor_pruebas = create_engine(URL_PRUEBAS, pool_pre_ping=True)
SesionPruebas = sessionmaker(bind=motor_pruebas, autoflush=False, expire_on_commit=False)


def test_pipeline_resuelve_persona_y_omite_duplicado():
    """La segunda entrega del mismo evento conserva un solo registro."""
    assert motor_pruebas.dialect.name == "postgresql"
    sesion = SesionPruebas()
    try:
        sufijo = os.urandom(5).hex()
        aula = Aula(nombre=f"Aula prueba {sufijo}")
        persona = Persona(nombres="Prueba", apellidos=sufijo)
        sesion.add_all([aula, persona])
        sesion.flush()
        terminal = Terminal(
            nombre=f"terminal-{sufijo}",
            ip="127.0.0.1",
            aula_id=aula.id,
            estado=EstadoTerminal.DESCONECTADO,
            modo="simulado",
        )
        sesion.add(terminal)
        sesion.flush()
        sesion.add(
            UsuarioTerminal(
                terminal_id=terminal.id, user_id_terminal=1234, persona_id=persona.id, nombre_terminal="Prueba"
            )
        )
        sesion.commit()
        evento = {
            "user_id": 1234,
            "timestamp": "2026-09-28T10:00:00+00:00",
            "tipo": "entrada",
            "metodo_verificacion": "huella",
        }
        pipeline = PipelineMarcaciones(SesionPruebas)
        assert pipeline.procesar(terminal.id, evento) is True
        assert pipeline.procesar(terminal.id, evento) is False
        cantidad = sesion.execute(
            text("SELECT count(*) FROM marcaciones WHERE terminal_id=:id"), {"id": terminal.id}
        ).scalar_one()
        assert cantidad == 1
    finally:
        sesion.rollback()
        sesion.close()
