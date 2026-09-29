# Pruebas

La prueba de integración exige PostgreSQL dedicado `gateway_test`. Arranque `docker compose up -d postgres` (la primera inicialización crea ese DB), instale `requirements.txt` y ejecute `pytest`. Puede indicarse otro destino seguro con `TEST_DATABASE_URL`. La prueba elimina y recrea las tablas de ese destino, por lo que no debe apuntar a la base de datos de uso normal.
