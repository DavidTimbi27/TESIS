"""Copia aulas, cuentas y marcaciones legadas desde SQLite a PostgreSQL."""

from __future__ import annotations
import argparse
import sqlite3
from pathlib import Path
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert
from gateway.base_datos import engine
import models  # noqa: F401


def copiar_tabla(origen: sqlite3.Connection, destino: str) -> int:
    """Copia filas por nombre de columna y omite IDs ya presentes."""
    meta = MetaData()
    tabla_destino = Table(destino, meta, autoload_with=engine)
    disponibles = {col[1] for col in origen.execute(f"PRAGMA table_info({destino})")}
    columnas = [col.name for col in tabla_destino.columns if col.name in disponibles]
    origen.row_factory = sqlite3.Row
    filas = origen.execute(f"SELECT {', '.join(columnas)} FROM {destino}").fetchall()
    if not filas:
        return 0
    with engine.begin() as conexion:
        for fila in filas:
            valores = {col: fila[col] for col in columnas}
            if destino == "aulas" and valores.get("estado"):
                valores["estado"] = str(valores["estado"]).split(".")[-1]
            if destino == "usuarios" and valores.get("rol"):
                valores["rol"] = str(valores["rol"]).split(".")[-1]
            sentencia = insert(tabla_destino).values(**valores).on_conflict_do_nothing()
            conexion.execute(sentencia)
        # Los IDs importados deben dejar la secuencia PostgreSQL en el máximo usado.
        if "id" in columnas:
            conexion.exec_driver_sql(
                f"SELECT setval(pg_get_serial_sequence('{destino}', 'id'), COALESCE((SELECT MAX(id) FROM \"{destino}\"), 1), true)"
            )
    return len(filas)


def main() -> None:
    """Valida SQLite, exige migraciones destino y copia en orden FK."""
    parser = argparse.ArgumentParser(description="Migra datos del prototipo SQLite a PostgreSQL")
    parser.add_argument("--origen", default="tesis.db", help="Archivo SQLite de origen")
    argumentos = parser.parse_args()
    ruta = Path(argumentos.origen)
    if not ruta.is_file():
        parser.error(f"No existe la base SQLite: {ruta}")
    origen = sqlite3.connect(ruta)
    try:
        totales = {}
        for tabla in ("usuarios", "aulas", "marcaciones_log"):
            existe = origen.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tabla,)).fetchone()
            totales[tabla] = copiar_tabla(origen, tabla) if existe else 0
        print("Filas revisadas (las existentes en destino no se duplican):")
        for tabla, total in totales.items():
            print(f"  {tabla}: {total}")
    finally:
        origen.close()


if __name__ == "__main__":
    main()
