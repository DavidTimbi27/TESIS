# Cobertura de pruebas

## Protocolo

La suite debe ejecutarse contra PostgreSQL de pruebas dedicado (`TEST_DATABASE_URL` termina en `_test`) porque `tests/conftest.py` recrea su esquema. Herramientas: `pip install -r requirements-dev.txt`; desde PowerShell:

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://<usuario>:<password-url-safe>@localhost:5432/gateway_test'
pytest --cov=auth --cov=main --cov=models --cov=gateway --cov-report=term-missing --cov-report=xml:coverage.xml
```

No se debe copiar `coverage.xml` ni el resumen al capítulo hasta registrar fecha, commit y entorno PostgreSQL usado.

## Resultado de esta revisión

**Ejecución intentada, bloqueada por PostgreSQL inaccesible.** Con pytest 9.1.1 se recogieron 15 tests. Los 15 fallaron en el fixture autouse de inicialización porque no se pudo conectar al servidor PostgreSQL. Coverage imprimió 38% sobre código parcialmente importado antes del error; ese número **no es cobertura de una suite aprobada** y no debe citarse como resultado. Se requiere reejecutar en Docker/servidor PostgreSQL operativo. Ejecutar sin `TEST_DATABASE_URL` queda bloqueado a propósito y evita que la suite cree/borré tablas en una base elegida por defecto.
