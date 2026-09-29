# Prueba de carga Locust — 2026-09-28

## Resultado

| Indicador | Resultado |
|---|---:|
| Duración configurada | 15 minutos |
| Rampa | 10 a 200 usuarios concurrentes |
| Concurrencia máxima observada | 200 |
| Solicitudes | 73.109 |
| Solicitudes fallidas | 0 |
| Tasa de error | 0,000 % |
| Throughput agregado | 81,29 solicitudes/s |
| p50 | 9 ms |
| p95 | 33 ms |
| p99 | 66 ms |
| Punto de quiebre | No alcanzado hasta 200 usuarios según la regla de 3 muestras consecutivas con p95 > 200 ms o errores > 1 % |

## Entorno y alcance

- Fecha/hora local: 2026-09-28, aproximadamente 21:17–21:32 (America/Guayaquil).
- Equipo: Windows, AMD Ryzen 7 5700X, 31,9 GiB RAM.
- Servicios: Docker Desktop, API FastAPI y PostgreSQL 16 en el mismo equipo; peticiones a `http://127.0.0.1:8000`.
- Modo: desarrollo, terminales simulados; JWT temporal de cuenta `consulta` en memoria/entorno. El token no se guardó en los artefactos.
- Consumo observado en una muestra intermedia: API 72 MiB y PostgreSQL 46 MiB. No representa máximos.
- La carga consultó ocupación, marcaciones, sesiones, alertas y salud; no creó marcaciones ni operó hardware.

Los CSV de estadística/historial y el reporte HTML adyacentes son las fuentes reproducibles. La prueba mide este equipo local y su configuración de desarrollo; no demuestra capacidad del piloto en otra máquina/red ni bajo TLS. No usar estos valores como SLO de producción sin repetir en infraestructura de staging equivalente.
