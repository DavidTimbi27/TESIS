# Diseño de red: VLAN biométrica y ACL

## Segmentación recomendada

Asigne una VLAN exclusiva a los terminales biométricos (por ejemplo, VLAN 240, subred `10.24.0.0/24`). El gateway debe tener una interfaz/IP estable en esa VLAN (ejemplo `10.24.0.10`). No conecte terminales a Wi-Fi de usuarios ni exponga su protocolo a Internet.

```mermaid
flowchart LR
    U[Personal autorizado] -->|HTTPS 443| FW[Firewall / balanceador]
    FW -->|443| N[Nginx TLS<br/>Docker edge 172.30.0.2]
    N -->|HTTP interno 8000<br/>X-Forwarded-For sobrescrito| A[FastAPI<br/>172.30.0.3]
    A -->|5432 solo red interna| P[(PostgreSQL<br/>sin puerto publicado)]
    A -->|TCP 4370<br/>IP gateway 10.24.0.10| FW2[ACL L3 hacia VLAN 240]
    FW2 --> T1[ZKTeco A-101<br/>10.24.0.21]
    FW2 --> T2[ZKTeco A-102<br/>10.24.0.22]
    X[Otras VLAN / Internet] -. denegar .-> T1
    X -. denegar .-> T2
```

El gateway inicia la conexión TCP al dispositivo en 4370; no se publica el puerto del terminal hacia clientes. Compruebe puerto/protocolo de los IN01-A instalados antes de aplicar las reglas finales.

## Matriz mínima de ACL

| Origen | Destino | Protocolo/puerto | Acción | Motivo |
|---|---|---:|---|---|
| Usuarios autorizados | IP del proxy | TCP 443 | Permitir | UI y API con TLS |
| Clientes | Proxy | TCP 80 | Permitir solo redirección HTTPS | Sin contenido en claro |
| IP de salida del gateway | VLAN 240 | TCP 4370 | Permitir | Sesiones iniciadas por el lector |
| VLAN 240 | IP del gateway | TCP 4370, sesiones nuevas | Denegar | El terminal no inicia órdenes hacia el gateway |
| VLAN 240 | PostgreSQL / gestión | Cualquier otro | Denegar | Aislamiento |
| Orígenes distintos al gateway | VLAN 240 | TCP 4370 | Denegar y registrar | Impide órdenes directas |
| Red Docker edge | PostgreSQL | TCP 5432 | Denegar | Solo `api` y `postgres` comparten `datos` |
| Nginx `172.30.0.2` | API `172.30.0.3` | TCP 8000 | Permitir | HTTP/WebSocket interno |
| API `172.30.0.3` | PostgreSQL | TCP 5432 | Permitir | Persistencia |

Permita respuestas `established/related`. Configure NTP/DNS de terminales solo hacia servidores aprobados. Si se requiere administración del equipo, hágala desde una estación concreta; no abra ese acceso a toda la VLAN.

## IP real para el límite de login

En el perfil piloto, Nginx sobrescribe `X-Forwarded-For` con `$remote_addr`; su IP queda fija en `172.30.0.2`. Uvicorn usa `--proxy-headers --forwarded-allow-ips=172.30.0.2`. SlowAPI lee `request.client.host` y obtiene la IP que Nginx vio. No use `--forwarded-allow-ips=*` ni acepte XFF del cliente sin validarlo.

Si hay un balanceador delante de Nginx, confíe el encabezado de IP solo desde las direcciones de ese balanceador mediante `real_ip_header`/`set_real_ip_from`; ajuste la lista confiable de Uvicorn y pruebe el trayecto. XFF abierto permite evadir el rate limit.

## Validación

1. Reserve IP del gateway y VLAN de terminales; compruebe que `172.30.0.0/24` no colisione con una red existente de Docker.
2. Desde el gateway pruebe `Test-NetConnection <ip-terminal> -Port 4370` (Windows) o `nc -vz <ip-terminal> 4370` (Linux). Confirme que otras VLAN no conecten.
3. Compruebe que la ACL ve la IP de origen prevista y que no hay NAT inesperado.
4. Pruebe el rate limit detrás del proxy desde dos IP cliente y un XFF falsificado; cada IP real debe tener su propia cuota y el valor falsificado debe ignorarse.
5. Verifique que PostgreSQL no publica puerto en host y que solo la red `datos` lo alcanza.
