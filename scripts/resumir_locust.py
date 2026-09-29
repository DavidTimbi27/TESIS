"""Resume estadísticas CSV de Locust sin dependencias adicionales."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def _numero(fila: dict[str, str], *nombres: str) -> float:
    """Lee primera columna disponible tolerando encabezados de Locust."""
    for nombre in nombres:
        valor = fila.get(nombre, "")
        if valor:
            try:
                return float(valor)
            except ValueError:
                continue
    return 0.0


def _punto_quiebre(ruta: Path, limite_p95: float, limite_error: float) -> str:
    """Busca tres muestras consecutivas sobre SLO/tasa de error definidos."""
    if not ruta.exists():
        return "No determinado: falta el CSV de historial."
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    consecutivas = 0
    inicio = None
    for fila in filas:
        fallas_s = _numero(fila, "Failures/s", "Current Failure/s", "Total Failure/s")
        solicitudes_s = _numero(fila, "Requests/s", "Current Request/s", "Total Request/s")
        error = 100.0 * fallas_s / (fallas_s + solicitudes_s) if fallas_s + solicitudes_s else 0.0
        p95 = _numero(fila, "95%", "95% Response Time")
        supera = p95 > limite_p95 or error > limite_error
        if supera:
            if consecutivas == 0:
                inicio = fila.get("Timestamp", "timestamp desconocido")
            consecutivas += 1
            if consecutivas >= 3:
                return f"Desde {inicio}: 3 muestras consecutivas con p95 > {limite_p95:g} ms o errores > {limite_error:g}%."
        else:
            consecutivas = 0
            inicio = None
    return (
        f"No alcanzado hasta 200 usuarios: no hubo 3 muestras consecutivas sobre p95 {limite_p95:g} ms o error {limite_error:g}%."
        if filas
        else "No determinado: historial vacío."
    )


def main() -> None:
    """Genera un informe Markdown a partir de los ficheros de Locust."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stats", type=Path, required=True, help="CSV *_stats.csv de Locust")
    parser.add_argument("--history", type=Path, required=True, help="CSV *_stats_history.csv")
    parser.add_argument("--salida", type=Path, default=Path("docs/resultados_carga/resumen_locust.md"))
    parser.add_argument("--limite-p95-ms", type=float, default=200.0)
    parser.add_argument("--limite-error-pct", type=float, default=1.0)
    argumentos = parser.parse_args()
    if not argumentos.stats.exists():
        parser.error(f"No existe {argumentos.stats}")
    with argumentos.stats.open(encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    total = next((fila for fila in filas if fila.get("Name", "").strip().lower() == "aggregated"), None)
    if total is None:
        parser.error("El CSV de estadísticas no contiene la fila Aggregated")
    solicitudes = _numero(total, "Request Count", "Requests")
    fallas = _numero(total, "Failure Count", "Failures")
    tasa_error = 100.0 * fallas / solicitudes if solicitudes else 0.0
    usuarios_maximos = 0.0
    if argumentos.history.exists():
        with argumentos.history.open(encoding="utf-8-sig", newline="") as archivo:
            historial = list(csv.DictReader(archivo))
        usuarios_maximos = max((_numero(fila, "User Count", "Users") for fila in historial), default=0.0)
    informe = f"""# Resultado de carga Locust

> Complete/adjunte el CSV de origen y registre fecha, versión del commit, hardware y configuración PostgreSQL antes de citar en la tesis.

- Solicitudes completadas: {solicitudes:.0f}
- Solicitudes fallidas: {fallas:.0f}
- Tasa de error: {tasa_error:.3f}%
- Máxima concurrencia observada: {usuarios_maximos:.0f} usuarios
- Throughput promedio: {_numero(total, "Requests/s", "Total Request/s"):.2f} req/s
- Latencia p50: {_numero(total, "50%", "Median Response Time"):.2f} ms
- Latencia p95: {_numero(total, "95%", "95% Response Time"):.2f} ms
- Latencia p99: {_numero(total, "99%", "99% Response Time"):.2f} ms
- Punto de quiebre (regla: tres muestras consecutivas; p95 > {argumentos.limite_p95_ms:g} ms o error > {argumentos.limite_error_pct:g}%): {_punto_quiebre(argumentos.history, argumentos.limite_p95_ms, argumentos.limite_error_pct)}
- CSV estadísticas: `{argumentos.stats.as_posix()}`
- CSV historial: `{argumentos.history.as_posix()}`

El throughput y los percentiles son agregados de Locust para la duración completa. El punto de quiebre se identifica por primera vez al persistir durante al menos tres intervalos del historial. Esta regla operacional debe mantenerse al comparar ejecuciones.
"""
    argumentos.salida.parent.mkdir(parents=True, exist_ok=True)
    argumentos.salida.write_text(informe, encoding="utf-8")
    print(argumentos.salida)


if __name__ == "__main__":
    main()
