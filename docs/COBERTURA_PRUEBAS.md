# Cobertura de pruebas

## Protocolo

La suite debe ejecutarse contra PostgreSQL de pruebas dedicado (`TEST_DATABASE_URL` termina en `_test`) porque `tests/conftest.py` recrea su esquema. Herramientas: `pip install -r requirements-dev.txt`; desde PowerShell:

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://<usuario>:<password-url-safe>@localhost:5432/gateway_test'
pytest --cov=auth --cov=main --cov=models --cov=gateway --cov-report=term-missing --cov-report=xml:coverage.xml
```

No se debe copiar `coverage.xml` ni el resumen al capítulo hasta registrar fecha, commit y entorno PostgreSQL usado.

## Resultado de esta revisión

**Pendiente de medición contra PostgreSQL.** En este entorno el daemon Docker/PostgreSQL no fue accesible; por ello no hay porcentaje de cobertura defendible para reportar. Ejecutar `pytest` sin `TEST_DATABASE_URL` queda bloqueado a propósito y evita que la suite cree/borré tablas en una base elegida por defecto. El usuario verificó previamente sus fases contra PostgreSQL, pero esa ejecución no produce un artefacto de cobertura del estado actual.
