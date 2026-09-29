"""Consultas y escrituras de terminales para la CLI del simulador."""

from __future__ import annotations
from sqlalchemy.orm import Session
from models import Aula, EstadoTerminal, Persona, Terminal, UsuarioTerminal


def crear_terminal(sesion: Session, nombre: str, ip: str, aula_nombre: str, modo: str) -> Terminal:
    """Registra aula demostrativa si falta y crea su terminal asociado."""
    aula = sesion.query(Aula).filter_by(nombre=aula_nombre).one_or_none()
    if aula is None:
        aula = Aula(nombre=aula_nombre)
        sesion.add(aula)
        sesion.flush()
    terminal = Terminal(
        nombre=nombre, ip=ip, puerto=4370, aula_id=aula.id, modo=modo, estado=EstadoTerminal.DESCONECTADO
    )
    sesion.add(terminal)
    sesion.commit()
    sesion.refresh(terminal)
    return terminal


def enlazar_usuario(sesion: Session, terminal: Terminal, user_id: int, nombre: str) -> UsuarioTerminal:
    """Crea persona de simulación y asociación UID terminal-persona."""
    nombre_partes = nombre.strip().split(" ", 1)
    persona = Persona(
        nombres=nombre_partes[0], apellidos=nombre_partes[1] if len(nombre_partes) > 1 else "", rol="profesor"
    )
    sesion.add(persona)
    sesion.flush()
    relacion = UsuarioTerminal(
        terminal_id=terminal.id, user_id_terminal=user_id, persona_id=persona.id, nombre_terminal=nombre
    )
    sesion.add(relacion)
    sesion.commit()
    return relacion
