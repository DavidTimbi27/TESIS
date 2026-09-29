# Resultado de carga Locust

> Complete/adjunte el CSV de origen y registre fecha, versión del commit, hardware y configuración PostgreSQL antes de citar en la tesis.

- Solicitudes completadas: 73109
- Solicitudes fallidas: 0
- Tasa de error: 0.000%
- Máxima concurrencia observada: 200 usuarios
- Throughput promedio: 81.29 req/s
- Latencia p50: 9.00 ms
- Latencia p95: 33.00 ms
- Latencia p99: 66.00 ms
- Punto de quiebre (regla: tres muestras consecutivas; p95 > 200 ms o error > 1%): No alcanzado hasta 200 usuarios: no hubo 3 muestras consecutivas sobre p95 200 ms o error 1%.
- CSV estadísticas: `docs/resultados_carga/locust_stats.csv`
- CSV historial: `docs/resultados_carga/locust_stats_history.csv`

El throughput y los percentiles son agregados de Locust para la duración completa. El punto de quiebre se identifica por primera vez al persistir durante al menos tres intervalos del historial. Esta regla operacional debe mantenerse al comparar ejecuciones.
