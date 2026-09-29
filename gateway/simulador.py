"""CLI de terminales, enrolamiento y escenarios sin dispositivo físico."""

from __future__ import annotations
import argparse
import json
import logging
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from sqlalchemy.exc import SQLAlchemyError
from models import AlertaSistema, EstadoTerminal, Terminal
from gateway.base_datos import SessionLocal
from gateway.dispositivos import DispositivoFactory, DispositivoSimulado
from gateway.repositorios.terminales import crear_terminal, enlazar_usuario
from gateway.servicios.pipeline import PipelineMarcaciones
from gateway.servicios.resolutor_clase import ResolutorDeClase

logger = logging.getLogger("gateway.simulador")


def _terminal(sesion: Any, nombre: str) -> Terminal:
    """Busca terminal por nombre o falla con un mensaje CLI legible."""
    terminal = sesion.query(Terminal).filter_by(nombre=nombre).one_or_none()
    if terminal is None:
        raise ValueError(f"No existe el terminal '{nombre}'")
    return terminal


def _adaptador(terminal: Terminal) -> DispositivoSimulado:
    """Construye simulador y restaura en memoria usuarios persistidos."""
    dispositivo = DispositivoFactory.crear(terminal.nombre, terminal.ip, terminal.puerto, modo="simulado")
    assert isinstance(dispositivo, DispositivoSimulado)
    for usuario in terminal.usuarios:
        dispositivo.registrar_usuario(usuario.user_id_terminal, usuario.nombre_terminal)
    dispositivo.conectar()
    return dispositivo


def _emitir(pipeline: PipelineMarcaciones, terminal: Terminal, evento: dict[str, Any]) -> None:
    """Envía evento capturado al pipeline compartido de persistencia."""
    guardada = pipeline.procesar(terminal.id, evento)
    print("Marcación almacenada" if guardada else "Marcación repetida: no se duplicó")


def ejecutar(argumentos: argparse.Namespace) -> None:
    """Ejecuta el subcomando usando PostgreSQL y el pipeline común."""
    sesion = SessionLocal()
    pipeline = PipelineMarcaciones(SessionLocal, resolutor=ResolutorDeClase())
    try:
        if argumentos.comando == "crear-terminal":
            terminal = crear_terminal(sesion, argumentos.nombre, argumentos.ip, argumentos.aula, "simulado")
            print(f"Terminal '{terminal.nombre}' creado (id={terminal.id}, aula={argumentos.aula})")
        elif argumentos.comando == "enrolar":
            terminal = _terminal(sesion, argumentos.terminal)
            vinculo = enlazar_usuario(sesion, terminal, argumentos.user_id, argumentos.nombre)
            dispositivo = _adaptador(terminal)
            dispositivo.registrar_usuario(argumentos.user_id, argumentos.nombre)
            print(f"Usuario {argumentos.user_id} enrolado en '{terminal.nombre}' (persona={vinculo.persona_id})")
        elif argumentos.comando == "marcar":
            terminal = _terminal(sesion, argumentos.terminal)
            fecha = (
                datetime.strptime(argumentos.fecha, "%Y-%m-%d %H:%M")
                if argumentos.fecha
                else datetime.now().astimezone()
            )
            evento = {
                "user_id": argumentos.user_id,
                "timestamp": fecha,
                "tipo": argumentos.tipo,
                "metodo_verificacion": "huella",
            }
            _emitir(pipeline, terminal, evento)
        elif argumentos.comando == "escenario":
            datos = json.loads(Path(argumentos.archivo).read_text(encoding="utf-8"))
            for fila in datos:
                terminal = _terminal(sesion, fila["terminal"])
                evento = {
                    "user_id": int(fila["user_id"]),
                    "timestamp": datetime.fromisoformat(fila["fecha"]),
                    "tipo": fila.get("tipo", "entrada"),
                    "metodo_verificacion": fila.get("metodo_verificacion", "huella"),
                }
                _emitir(pipeline, terminal, evento)
        elif argumentos.comando == "flujo-continuo":
            terminales = sesion.query(Terminal).limit(argumentos.terminales).all()
            if not terminales:
                raise ValueError("Cree terminales simulados antes de iniciar el flujo")
            dispositivos = [_adaptador(terminal) for terminal in terminales]
            azar = random.Random(argumentos.semilla)
            print(f"Flujo activo para {len(terminales)} terminales; Ctrl+C detiene la simulación")
            try:
                while True:
                    dispositivo = azar.choice(dispositivos)
                    evento = dispositivo.generar_marcacion_aleatoria()
                    terminal = next(t for t in terminales if t.nombre == dispositivo.identificador)
                    _emitir(pipeline, terminal, evento)
                    time.sleep(argumentos.intervalo)
            except KeyboardInterrupt:
                print("Flujo continuo detenido")
            finally:
                for dispositivo in dispositivos:
                    dispositivo.desconectar()
        elif argumentos.comando == "caida":
            terminal = _terminal(sesion, argumentos.terminal)
            terminal.estado = EstadoTerminal.DESCONECTADO
            sesion.add(
                AlertaSistema(
                    terminal_id=terminal.id,
                    tipo="terminal_desconectado",
                    detalle=f"Simulación de caída del terminal {terminal.nombre}",
                )
            )
            sesion.commit()
            print(f"Terminal '{terminal.nombre}' marcado como desconectado; alerta creada")
    finally:
        sesion.close()


def crear_parser() -> argparse.ArgumentParser:
    """Define comandos, parámetros y validaciones de línea de comandos."""
    parser = argparse.ArgumentParser(description="Simulador de terminales biométricos del gateway")
    sub = parser.add_subparsers(dest="comando", required=True)
    crear = sub.add_parser("crear-terminal", help="Registra un terminal simulado")
    crear.add_argument("--nombre", required=True)
    crear.add_argument("--ip", required=True)
    crear.add_argument("--aula", required=True)
    enrolar = sub.add_parser("enrolar", help="Asocia un user_id a una persona y terminal")
    enrolar.add_argument("--terminal", required=True)
    enrolar.add_argument("--user-id", required=True, type=int)
    enrolar.add_argument("--nombre", required=True)
    marcar = sub.add_parser("marcar", help="Inyecta una marcación puntual")
    marcar.add_argument("--terminal", required=True)
    marcar.add_argument("--user-id", required=True, type=int)
    marcar.add_argument("--fecha")
    marcar.add_argument("--tipo", choices=["entrada", "salida"], default="entrada")
    escenario = sub.add_parser("escenario", help="Reproduce un archivo JSON de marcaciones")
    escenario.add_argument("--archivo", required=True)
    flujo = sub.add_parser("flujo-continuo", help="Produce marcaciones aleatorias para carga")
    flujo.add_argument("--terminales", type=int, default=1)
    flujo.add_argument("--intervalo", type=float, default=2.0)
    flujo.add_argument("--semilla", type=int)
    caida = sub.add_parser("caida", help="Marca un terminal fuera de línea")
    caida.add_argument("--terminal", required=True)
    return parser


def main() -> None:
    """Valida argumentos y convierte errores de ejecución a salida CLI."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = crear_parser()
    argumentos = parser.parse_args()
    try:
        ejecutar(argumentos)
    except (ValueError, KeyError, OSError, SQLAlchemyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
