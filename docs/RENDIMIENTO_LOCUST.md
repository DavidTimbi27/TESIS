# Protocolo de rendimiento para Capítulo 4

## Escenario reproducible

- Cliente Locust: `locustfile.py`.
- Rampa lineal: 10 usuarios al inicio hasta 200 a los 900 segundos (15 minutos); spawn máximo 1 usuario/s.
- Mezcla: ocupación 50%, marcaciones paginadas 30%, sesiones+alertas 10%, salud/API/PostgreSQL 10%. Espera de 0,8–2 s por usuario.
- Solo lecturas: la carga no contacta terminales ni crea marcaciones.
- Para evitar que login/bcrypt/rate-limit distorsione lecturas, Locust usa un JWT temporal de una cuenta activa en una base aislada. Su vigencia debe cubrir más de 15 minutos.
- Punto de quiebre operacional: primera ocasión en que tres muestras consecutivas superan p95 200 ms o error 1%. Historial Locust por defecto se registra cada 5 s.

## Preparación y ejecución

Use una base de pruebas o staging aislada, una cuenta `consulta` y ningún terminal en modo real. Para medir esta rampa, suba la duración JWT en ese entorno, por ejemplo a 25 minutos. No comparta el token temporal en capturas/logs.

```powershell
python scripts/generar_token_carga.py --usuario-id 123 --minutos 25
$env:LOCUST_BEARER_TOKEN = '<copie el token temporal>'
locust -f locustfile.py --headless --host http://127.0.0.1:8000 --run-time 15m --csv docs/resultados_carga/locust --csv-full-history --html docs/resultados_carga/reporte_locust.html
python scripts/resumir_locust.py --stats docs/resultados_carga/locust_stats.csv --history docs/resultados_carga/locust_stats_history.csv --salida docs/resultados_carga/resumen_locust.md
```

En el piloto, use HTTPS y un certificado de confianza válido. El token se genera desde la misma DB y debe pertenecer a una cuenta de rol `consulta`.

## Resultados

No se inventaron métricas. Esta edición no alcanzó el daemon Docker (`docker_engine` devolvió permiso denegado), así que no pudo correr la rampa contra un stack accesible desde este entorno. Al ejecutar el protocolo, archive CSV e HTML aquí y complete:

| Métrica | Resultado | Unidad |
|---|---:|---|
| Solicitudes totales/fallidas | Pendiente de ejecución | conteo |
| Throughput agregado | Pendiente de ejecución | solicitudes/s |
| p50 / p95 / p99 | Pendiente de ejecución | ms |
| Tasa de error | Pendiente de ejecución | % |
| Máxima concurrencia observada | Pendiente de ejecución | usuarios |
| Punto de quiebre (regla anterior) | Pendiente de ejecución | tiempo/usuarios |

Registre también commit, fecha, equipo/CPU/memoria, SO, límites del pool PostgreSQL y latencia de red. Sin esos datos las ejecuciones no son comparables ni defendibles como resultado de tesis.
