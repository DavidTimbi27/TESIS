# Cobertura de pruebas

## Protocolo

La suite debe ejecutarse contra PostgreSQL de pruebas dedicado (`TEST_DATABASE_URL` termina en `_test`) porque `tests/conftest.py` recrea su esquema. Herramientas: `pip install -r requirements-dev.txt`; desde PowerShell:

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://<usuario>:<password-url-safe>@localhost:5432/gateway_test'
pytest --cov=auth --cov=main --cov=models --cov=gateway --cov-report=term-missing --cov-report=xml:coverage.xml
```

No se debe copiar `coverage.xml` ni el resumen al capítulo hasta registrar fecha, commit y entorno PostgreSQL usado.

## Resultado de esta revisión

**Resultado medido:** pytest 9.1.1 — **15 passed** contra PostgreSQL `gateway_test`; cobertura total **51%** (1.455 sentencias, 720 no cubiertas). Resolutor de clase: 83%; pipeline de marcaciones: 81%; API v1: 46%; aplicación principal: 31%. Los resultados completos están en `coverage.xml` (local, ignorado por Git) y se pueden regenerar con el comando anterior. El porcentaje global no cubre Dockerfile/Compose ni código JavaScript; las pruebas React están reportadas por separado.
