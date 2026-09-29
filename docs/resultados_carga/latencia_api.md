# Medicion de latencia API y sincronizacion — 2026-09-28

## API

Ejecucion: 50 muestras por ruta, 5 de calentamiento; FastAPI y PostgreSQL 16 en Docker Desktop en el mismo equipo. Base PostgreSQL aislada `gateway_test`; HTTP local sin TLS. Sin errores.

| Ruta/medida | p50 | p95 | p99 | Max | Unidad |
|---|---:|---:|---:|---:|---|
| Salud, RTT | 2,883 | 3,501 | 36,707 | 36,707 | ms |
| Salud, procesamiento FastAPI | 1,376 | 1,668 | 34,547 | 34,547 | ms |
| Ocupacion protegida, RTT | 5,091 | 5,757 | 5,933 | 5,933 | ms |
| Ocupacion protegida, procesamiento FastAPI | 3,468 | 3,903 | 4,265 | 4,265 | ms |

El p99 de salud incluye una muestra atipica; reporto tambien la mediana y p95 para hacer visible ese efecto. Ambos p95 internos medidos estan por debajo del objetivo de 200 ms en este entorno local.

## Sincronizacion simulador → PostgreSQL → API

El script inserto diez marcaciones sinteticas mediante el pipeline compartido y cronometro hasta que cada registro fue visible en la API. Resultado: media 17,496 ms; p50 15,555 ms; p95/p99/max 30,340 ms; diez muestras, sin timeout.

El JSON con mediciones completas esta en `latencia_api.json`. La prueba uso una API conectada a `gateway_test`; despues se restauro la API a la base de desarrollo `gateway` y se eliminaron las cuentas y terminales temporales.

El alcance es una medicion de loopback en una sola maquina y sin TLS. No representa latencia de red, proxy HTTPS ni hardware ZKTeco real.
