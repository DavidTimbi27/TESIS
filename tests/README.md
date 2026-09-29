# Pruebas

La suite requiere PostgreSQL dedicado cuyo nombre termine en `_test`; configura `TEST_DATABASE_URL` explícitamente y verifica que apunte a PostgreSQL. El fixture borra y recrea el esquema de esa base. Nunca uses la URL de desarrollo o producción.

Instala herramientas con `pip install -r requirements-dev.txt`, inicia PostgreSQL con `docker compose up -d postgres`, establece `TEST_DATABASE_URL` con credenciales suministradas por entorno y ejecuta `python -m pytest`. Para cobertura usa el comando de `docs/COBERTURA_PRUEBAS.md`.
