# Gateway biométrico — Universidad de Cuenca

Backend FastAPI para integrar terminales biométricos ZKTeco, persistir marcaciones en PostgreSQL y presentar aulas, sesiones y alertas mediante cliente React.

## Inicio rápido (PowerShell)

1. Copie `.env.example` a `.env` y sustituya todos los valores `REEMPLAZAR` con secretos aleatorios. No versionar `.env`.
2. Levante desarrollo con `docker compose up --build -d`.
3. Cree el administrador con `python scripts/crear_admin.py` usando el mismo entorno de base de datos.
4. Acceda a `http://localhost:8000`. El frontend React debe estar compilado en la imagen o con `cd frontend; npm ci; npm run build`.

La primera cuenta se crea de forma interactiva. Las cuentas de demostración solo se generan cuando `APP_ENV=development`.

## Desarrollo y pruebas

- Backend: `python -m pip install -r requirements-dev.txt`, `ruff check .`, `mypy auth.py main.py models.py gateway scripts`.
- Frontend: desde `frontend/`, `npm ci`, `npm run lint`, `npm test`, `npm run build`.
- Pruebas backend: asigne `TEST_DATABASE_URL` a una base PostgreSQL dedicada cuyo nombre termine en `_test`; la suite recrea sus tablas. Consulte `tests/README.md` y `docs/COBERTURA_PRUEBAS.md`.
- Datos SQLite legados: `python scripts/migrar_sqlite_postgres.py --origen tesis.db`.
- CLI de simulación: `python -m gateway.simulador --help`.

## Operación

La guía de despliegue, mediciones, TLS, VLAN/ACL y activación segura de terminales físicos está en [docs/GUIA_OPERACION.md](docs/GUIA_OPERACION.md). `docker-compose.prod.yml` es una topología piloto con Nginx TLS, PostgreSQL sin puerto publicado y secretos externos.

El frontend legado fue retirado tras guardarse en la etiqueta Git `frontend-legacy-v2.2.0`.
