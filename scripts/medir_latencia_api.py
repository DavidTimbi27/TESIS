"""Mide RTT, tiempo FastAPI y sincronización simulador→PostgreSQL→API."""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def percentil(valores: list[float], porcentaje: float) -> float | None:
    """Calcula percentil nearest-rank de manera reproducible."""
    if not valores:
        return None
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, int((porcentaje / 100) * len(ordenados) + 0.999999) - 1))
    return round(ordenados[indice], 3)


def resumen(valores: list[float]) -> dict[str, float | None]:
    """Resume latencias en milisegundos sin depender de pandas."""
    return {
        "n": len(valores),
        "media_ms": round(statistics.mean(valores), 3) if valores else None,
        "p50_ms": percentil(valores, 50),
        "p95_ms": percentil(valores, 95),
        "p99_ms": percentil(valores, 99),
        "max_ms": round(max(valores), 3) if valores else None,
    }


class ClienteMedicion:
    """Cliente API con una renovación de access JWT cuando sea necesario."""

    def __init__(self, base_url: str, usuario: str, contrasena: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.http = requests.Session()
        self.token = ""
        respuesta = self.http.post(
            f"{self.base_url}/api/v1/auth/login", json={"username": usuario, "password": contrasena}, timeout=10
        )
        respuesta.raise_for_status()
        self.token = respuesta.json()["access_token"]

    def get(self, ruta: str) -> requests.Response:
        """Ejecuta GET y renueva una vez ante access token vencido."""
        respuesta = self.http.get(
            f"{self.base_url}{ruta}", headers={"Authorization": f"Bearer {self.token}"}, timeout=15
        )
        if respuesta.status_code == 401:
            renovacion = self.http.post(f"{self.base_url}/api/v1/auth/refresh", timeout=10)
            renovacion.raise_for_status()
            self.token = renovacion.json()["access_token"]
            respuesta = self.http.get(
                f"{self.base_url}{ruta}", headers={"Authorization": f"Bearer {self.token}"}, timeout=15
            )
        respuesta.raise_for_status()
        return respuesta


def medir_sync(cliente: ClienteMedicion, terminal_id: int, repeticiones: int, timeout: float) -> list[float]:
    """Inserta UIDs sintéticos solo en DB *_test y cronometra su exposición API."""
    from sqlalchemy.engine import make_url

    from gateway.base_datos import SessionLocal, url_base_datos
    from gateway.servicios.pipeline import PipelineMarcaciones
    from gateway.servicios.resolutor_clase import ResolutorDeClase
    from models import Terminal

    url = make_url(url_base_datos())
    if not url.database or not url.database.endswith("_test"):
        raise RuntimeError("La inyección de marcaciones solo se permite en una base cuyo nombre termine en _test")
    sesion = SessionLocal()
    try:
        terminal = sesion.get(Terminal, terminal_id)
        if terminal is None:
            raise RuntimeError(f"No existe el terminal {terminal_id} en DATABASE_URL")
    finally:
        sesion.close()

    pipeline = PipelineMarcaciones(SessionLocal, resolutor=ResolutorDeClase())
    latencias: list[float] = []
    for indice in range(repeticiones):
        uid = random.SystemRandom().randint(900_000_000, 1_900_000_000) + indice
        marca = datetime.now(timezone.utc)
        inicio = time.perf_counter()
        pipeline.procesar(
            terminal_id, {"user_id": uid, "timestamp": marca, "tipo": "entrada", "metodo_verificacion": "benchmark"}
        )
        limite = time.monotonic() + timeout
        while time.monotonic() < limite:
            respuesta = cliente.get("/api/v1/marcaciones?pagina=1&tamano=200")
            if any(
                fila["terminal_id"] == terminal_id and fila["user_id_terminal"] == uid
                for fila in respuesta.json()["items"]
            ):
                latencias.append((time.perf_counter() - inicio) * 1000)
                break
            time.sleep(0.05)
        else:
            raise TimeoutError(f"Marcación sintética UID {uid} no apareció en la API en {timeout:g}s")
    return latencias


def main() -> None:
    """Corre muestras de calentamiento y escribe JSON fechado con mediciones."""
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.getenv("BENCHMARK_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--muestras", type=int, default=200)
    parser.add_argument("--calentamiento", type=int, default=10)
    parser.add_argument("--terminal-id", type=int, help="Habilita sync de marcaciones sintéticas en DB *_test")
    parser.add_argument("--muestras-sync", type=int, default=10)
    parser.add_argument("--timeout-sync", type=float, default=5.0)
    parser.add_argument("--salida", type=Path, default=Path("docs/resultados_carga/latencia_api.json"))
    argumentos = parser.parse_args()
    usuario, contrasena = os.getenv("BENCHMARK_USERNAME"), os.getenv("BENCHMARK_PASSWORD")
    if not usuario or not contrasena:
        parser.error("Defina BENCHMARK_USERNAME y BENCHMARK_PASSWORD en el entorno; no los pase en argumentos")
    if not 1 <= argumentos.muestras <= 10000 or not 0 <= argumentos.calentamiento <= 1000:
        parser.error("Muestras fuera del rango permitido")
    cliente = ClienteMedicion(argumentos.base_url, usuario, contrasena)
    rutas = {"salud_api_postgres": "/api/v1/health", "ocupacion_protegida": "/api/v1/ocupacion"}
    resultados: dict[str, dict[str, object]] = {}
    errores: dict[str, int] = {}
    for nombre, ruta in rutas.items():
        for _ in range(argumentos.calentamiento):
            cliente.get(ruta)
        rtt: list[float] = []
        servidor: list[float] = []
        errores[nombre] = 0
        for _ in range(argumentos.muestras):
            inicio = time.perf_counter()
            try:
                respuesta = cliente.get(ruta)
                rtt.append((time.perf_counter() - inicio) * 1000)
                encabezado = respuesta.headers.get("X-API-Time-Ms")
                if encabezado is not None:
                    servidor.append(float(encabezado))
            except (requests.RequestException, ValueError):
                errores[nombre] += 1
        resultados[nombre] = {
            "round_trip": resumen(rtt),
            "procesamiento_api": resumen(servidor),
            "errores": errores[nombre],
        }

    sync = None
    if argumentos.terminal_id is not None:
        if not 1 <= argumentos.muestras_sync <= 1000:
            parser.error("--muestras-sync debe estar entre 1 y 1000")
        sync = resumen(medir_sync(cliente, argumentos.terminal_id, argumentos.muestras_sync, argumentos.timeout_sync))
    informe = {
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": argumentos.base_url,
        "muestras": argumentos.muestras,
        "calentamiento_descartado": argumentos.calentamiento,
        "objetivo_api_ms": 200,
        "resultados_api": resultados,
        "sincronizacion_simulador_a_api": sync,
        "notas": [
            "X-API-Time-Ms mide el procesamiento FastAPI; round_trip incluye cliente, red y servidor.",
            "La sincronización usa la canalización y confirma la visibilidad HTTP de la marcación.",
            "Las muestras sintéticas generan registros/alertas y solo se permiten en una base *_test.",
        ],
    }
    argumentos.salida.parent.mkdir(parents=True, exist_ok=True)
    argumentos.salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
