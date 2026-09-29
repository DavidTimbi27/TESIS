"""Diagnóstico ZKTeco de solo lectura: red, reloj, usuarios y asistencias."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sys
from datetime import datetime

from dotenv import load_dotenv


def diagnosticar(ip: str, puerto: int, timeout: int) -> int:
    """Conecta y consulta datos sin llamar comandos de escritura pyzk."""
    try:
        from zk import ZK
    except ImportError:
        print(
            json.dumps(
                {"etapa": "dependencia", "ok": False, "detalle": "Instale pyzk desde requirements.txt"},
                ensure_ascii=False,
            )
        )
        return 2
    try:
        password_comunicacion = int(os.getenv("ZK_COMM_PASSWORD", "0"))
    except ValueError:
        print(
            json.dumps(
                {"etapa": "configuracion", "ok": False, "detalle": "ZK_COMM_PASSWORD debe ser un entero"},
                ensure_ascii=False,
            )
        )
        return 2

    cliente = ZK(ip, port=puerto, timeout=timeout, password=password_comunicacion, force_udp=False, ommit_ping=True)
    conexion = None
    resultados: dict[str, object] = {"ip": ip, "puerto": puerto, "solo_lectura": True}
    try:
        conexion = cliente.connect()
        resultados["conexion"] = {"ok": True}
        hora = conexion.get_time()
        resultados["hora_terminal"] = {
            "ok": True,
            "valor": hora.isoformat() if isinstance(hora, datetime) else str(hora),
        }
        usuarios = conexion.get_users()
        resultados["usuarios"] = {"ok": True, "cantidad": len(usuarios)}
        marcaciones = conexion.get_attendance()
        fechas: list[datetime] = [
            fila.timestamp for fila in marcaciones if isinstance(getattr(fila, "timestamp", None), datetime)
        ]
        ultima = max(fechas, default=None)
        resultados["marcaciones"] = {
            "ok": True,
            "cantidad": len(marcaciones),
            "ultima_fecha": ultima.isoformat() if ultima else None,
        }
        resultados["diagnostico"] = "correcto"
        returncode = 0
    except Exception as error:  # pyzk expone varias excepciones específicas según el firmware.
        resultados["diagnostico"] = "fallido"
        resultados["error"] = f"{type(error).__name__}: {error}"
        returncode = 1
    finally:
        if conexion is not None:
            try:
                conexion.disconnect()
            except Exception:
                resultados["desconexion"] = "falló la confirmación; el diagnóstico terminó"
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    return returncode


def main() -> None:
    """Valida que el objetivo sea una dirección IP privada y corre la lectura."""
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", required=True, help="IPv4/IPv6 privada asignada al terminal")
    parser.add_argument("--puerto", type=int, default=4370)
    parser.add_argument("--timeout", type=int, default=5)
    argumentos = parser.parse_args()
    try:
        destino = ipaddress.ip_address(argumentos.ip)
    except ValueError:
        parser.error("--ip debe ser una dirección IPv4/IPv6 literal, no nombre DNS")
    if destino.is_global or destino.is_multicast or destino.is_unspecified or destino.is_loopback:
        parser.error("Por seguridad, use la IP privada del terminal en la VLAN biométrica")
    if not 1 <= argumentos.puerto <= 65535 or not 1 <= argumentos.timeout <= 30:
        parser.error("Puerto o timeout fuera del rango permitido")
    sys.exit(diagnosticar(str(destino), argumentos.puerto, argumentos.timeout))


if __name__ == "__main__":
    main()
