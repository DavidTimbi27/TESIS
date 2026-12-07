# Operación del gateway PostgreSQL y CLI

El gateway usa PostgreSQL. Copia `.env.example` a `.env` y levanta la base de datos y la API (sirve el frontend estático actual) con:

```powershell
docker compose up --build -d
```

La imagen aplica Alembic antes de iniciar FastAPI. Para un desarrollo local, instala dependencias y aplica la migración con `python -m pip install -r requirements.txt` y `alembic upgrade head`.

Carga los ejemplos de aula, docente, materia, horario y terminal con `python -m gateway.semilla`. Los comandos requieren esquema migrado:

En `APP_ENV=development`, el arranque de FastAPI también carga de forma idempotente `datos/horarios_piso3_bloqueB.csv`: crea/actualiza las aulas 301–309, conserva las demás aulas y registra sus 42 bloques. Las aulas sin capacidad indicada usan el valor de presentación predeterminado. Los horarios se agrupan bajo el periodo provisional `2026-2 provisional - Bloque B piso 3` (1 de septiembre de 2026 a 28 de febrero de 2027); confirma o ajusta esas fechas cuando se conozca el periodo académico real. Los docentes vacíos del CSV se muestran como “Docente sin asignar”.

```powershell
python -m gateway.simulador crear-terminal --nombre "Terminal Aula 101" --ip 127.0.0.1 --aula "Aula 101"
python -m gateway.simulador enrolar --terminal "Terminal Aula 101" --user-id 1045 --nombre "Juan Pérez"
python -m gateway.simulador marcar --terminal "Terminal Aula 101" --user-id 1045 --fecha "2026-09-28 08:00" --tipo entrada
python -m gateway.simulador escenario --archivo escenarios/ejemplo.json
python -m gateway.simulador flujo-continuo --terminales 1 --intervalo 2
python -m gateway.simulador caida --terminal "Terminal Aula 101"
```

El escenario JSON es una lista de objetos con `terminal`, `user_id`, `fecha` ISO-8601 y opcionalmente `tipo` y `metodo_verificacion`. Las fechas sin zona horaria en `marcar` usan el host. Los eventos se normalizan mediante `PipelineMarcaciones`, se guardan con idempotencia y se anuncian por WebSocket al consultar PostgreSQL.

Para trasladar los datos existentes, aplica primero Alembic y luego ejecuta `python scripts/migrar_sqlite_postgres.py --origen tesis.db`. El script copia `usuarios`, `aulas` y `marcaciones_log`, omite filas por ID que ya existan y no modifica el archivo SQLite.

`MODO_DISPOSITIVOS=simulado` es el valor inicial. Para terminales físicos configura `MODO_DISPOSITIVOS=real`, marca los registros de `terminales` con `modo=real` y reinicia el backend. El servicio crea un hilo lector por dispositivo con reintentos. Los IN01-A requieren TCP/4370 accesible; el enrolamiento de huella continúa siendo presencial.

Las pruebas de integración exigen PostgreSQL dedicado. `docker compose up -d postgres` crea `gateway_test` al inicializar un volumen nuevo. Instala dependencias y ejecuta `pytest`. La integración usa `TEST_DATABASE_URL` (predeterminado `gateway_test`), rechaza SQLite y recrea las tablas de esa base de pruebas.

## API v1 y cuentas de acceso

La interfaz actual inicia sesión en `POST /api/v1/auth/login` con `{"username":"...","password":"..."}`. El `access_token` se conserva en memoria del navegador; el refresh se entrega mediante cookie HttpOnly en `/api/v1/auth`. `POST /api/v1/auth/refresh` rota el refresh y devuelve otro access token. Reutilizar un refresh revocado revoca las sesiones activas de esa cuenta. `POST /api/v1/auth/logout` revoca la cookie. En producción configura HTTPS y `COOKIE_SECURE=true`.

Crea la primera cuenta administradora con el comando interactivo (pide la contraseña sin mostrarla):

```powershell
python scripts/crear_admin.py
```

Los roles son `admin` (gestión total), `operador` (operación) y `consulta` (lectura). La autorización se aplica en el servidor. El límite predeterminado de login es 5 intentos por minuto y dirección IP; puede cambiarse con `RATE_LIMIT_LOGIN`. Para múltiples instancias, configura un backend de almacenamiento compartido de SlowAPI.

La API versionada está bajo `/api/v1`: auth, aulas/ocupación, limpieza, usuarios, terminales, personas, marcaciones, sesiones, horarios, importación y reportes. El frontend existente ya usa estas rutas. Las rutas HTTP previas siguen habilitadas temporalmente, pero se anuncian como obsoletas (`deprecated`) y deben retirarse tras migrar cualquier consumidor externo.

## Pruebas y límites de despliegue

Instala dependencias, inicia PostgreSQL de Compose y ejecuta:

```powershell
docker compose up -d postgres
python -m pip install -r requirements.txt
$env:TEST_DATABASE_URL='postgresql+psycopg://gateway:gateway@localhost:5432/gateway_test'
pytest
```

La suite elimina y recrea las tablas de `TEST_DATABASE_URL`; el nombre debe terminar en `_test`. No configures esa variable contra una base con datos que deban conservarse. Incluye seis pruebas del resolutor y controles de token expirado, refresh reutilizado, rol y límite de login.

Las marcaciones de docentes se asignan a horarios del día y aula local del terminal con 15 minutos de tolerancia predeterminada. Si falta horario, la marcación se guarda, se crea una sesión sin horario y una alerta para revisión. Los bloques ambiguos generan alerta y usan desempate determinista. El resolutor usa `America/Guayaquil`.

React es el cliente activo, compilado en `frontend/` y servido desde `frontend/dist`. El esquema de m?dulos, roles y funciones vigentes se describe arriba; los tonos institucionales se mantienen en `frontend/src/estilos.css`.

## Cliente React (Fase 6)

El cliente React vive en `frontend/`. Para desarrollo local, inicia el backend en `localhost:8000`, y en otra terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Vite presenta el cliente y redirige `/api` (incluido WebSocket) al backend local. Verifica componentes y crea el paquete optimizado con:

```powershell
npm test
npm run build
```

El cliente legado fue retirado del ?rbol de trabajo despu?s de crear y verificar la etiqueta Git `frontend-legacy-v2.2.0`. Para recuperarlo: `git checkout frontend-legacy-v2.2.0 -- static/`. El servidor no ofrece fallback a `static/`.

React usa el azul Blue Reflex `#001781` y el rojo `#D2070F`, junto con colores secundarios de la referencia institucional: gris azulado `#DFE3EB`, verde `#77BC1F`/`#026937`, dorado `#CD9700`, crema `#F3E4B2`, tierra `#A26A37`, marrón `#6A412F` y lila `#8C84D6`. Los tonos claros se reservan para fondos y los oscuros para texto para conservar legibilidad; el logotipo horizontal se muestra en login y navegación. El dashboard recibe marcaciones/alertas por WebSocket y reconecta automáticamente; además consulta el estado cada 15 segundos para reflejar cambios de conexión de terminales que todavía no publican evento WebSocket propio.

Roles visibles: todos los roles consultan aulas, marcaciones, sesiones, horarios, personas y terminales; admin y operador pueden gestionar horarios y personas; solo admin puede dar de alta terminales. La API verifica además los permisos en servidor. Las pantallas muestran estados de carga, vacío y error.

Para validar el frontend en despliegue, ejecuta `npm test` y `npm run build`, y luego prueba login, navegación por roles, ocupación en vivo, filtros/exportación, CRUD e importación CSV contra PostgreSQL. La suite actual usa Vitest/Testing Library para login, rutas protegidas y dashboard; aún no incluye pruebas end-to-end de navegador.

Verificación local de cierre: `npm test` pasa con cuatro pruebas de componentes (login, protección de ruta y dashboard) y `npm run build` genera `frontend/dist`. Falta la prueba de navegación completa conectada al backend desde navegador; la validación PostgreSQL previa del usuario cubre Fases 1–5, no este cliente nuevo. El frontend anterior sigue en `static/` y se conserva hasta que se autorice retirarlo.

Paridad adicional: React ofrece búsqueda/filtro por estado de aula, acciones de limpieza para admin/operador, gestión de usuarios para admin, perfil y reportes. La antigua página «Configuración» era una maqueta local sin efecto persistente y no tiene sustituto de configuración real. El cliente anterior se conserva completo para comparación y no se retirará sin confirmación expresa.

Las descargas CSV/PDF de marcaciones respetan los filtros activos de fecha, aula, persona y materia de la tabla.

## Fase 7: calidad, despliegue y paso a modo real

### Validación local

Mantenga `.env` fuera del control de versiones. `POSTGRES_PASSWORD` debe ser una cadena URL-safe aleatoria y `JWT_SECRET` al menos 32 bytes aleatorios. El archivo `.env.example` solo tiene valores de reemplazo deliberadamente inválidos. Cree el administrador con `python scripts/crear_admin.py`; las cuentas demo de la semilla solo existen con `APP_ENV=development`.

```powershell
Copy-Item .env.example .env
# Edite .env: credenciales, DATABASE_URL, POSTGRES_PASSWORD y JWT_SECRET.
docker compose up --build -d
$env:TEST_DATABASE_URL = 'postgresql+psycopg://<usuario>:<password-url-safe>@localhost:5432/gateway_test'
pytest --cov=auth --cov=main --cov=models --cov=gateway --cov-report=term-missing --cov-report=xml:coverage.xml
ruff check .
mypy auth.py main.py models.py gateway scripts
cd frontend; npm ci; npm run lint; npm test; npm run build
```

La suite reconstruye el esquema y borra tablas de la base configurada, por lo que el nombre debe terminar en `_test`. Las dependencias de herramientas están en `requirements-dev.txt`. Registre el resultado de cobertura en `docs/COBERTURA_PRUEBAS.md` después de ejecutarlo sobre PostgreSQL; no use un valor de SQLite como sustituto.

### Compose de desarrollo y piloto

`docker-compose.yml` levanta PostgreSQL y API en desarrollo. `docker-compose.prod.yml` no publica PostgreSQL, separa redes de datos y borde, fija las direcciones internas Nginx `172.30.0.2` y API `172.30.0.3`, y publica solo 80/443. Antes de producción piloto, cree un archivo de variables fuera del repositorio con `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD` URL-safe y `JWT_SECRET`; instale `deploy/tls/fullchain.pem` y `deploy/tls/privkey.pem` mediante un canal seguro y aplique:

```powershell
docker compose --env-file .env.prod -f docker-compose.prod.yml config --quiet
docker compose --env-file .env.prod -f docker-compose.prod.yml up --build -d
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

El proxy fuerza HTTPS y sobrescribe `X-Forwarded-For` con la dirección cliente que observó. Uvicorn solo confía en `172.30.0.2`; no cambie a `*`. Si un balanceador legítimo precede a Nginx, permita sus IP explícitamente en `set_real_ip_from` y valide el origen antes de confiar en `X-Forwarded-For`. La topología y ACL recomendadas están en [RED_VLAN_ACLS.md](RED_VLAN_ACLS.md); los certificados y la renovación se explican en [deploy/tls/README.md](../deploy/tls/README.md).

### Paso exacto de simulación a un terminal físico

1. Haga respaldo de PostgreSQL y despliegue en una instancia piloto aislada. Confirme `APP_ENV=production`, secretos externos, certificado válido y cuenta administradora propia; en producción no se carga la semilla demo y el login PIN heredado está deshabilitado.
2. Separe los equipos en la VLAN biométrica, asigne IP privada fija, habilite TCP/4370 únicamente desde la IP del gateway y compruebe que no exista una ruta desde Internet. El gateway inicia la sesión con el dispositivo.
3. Confirme el modelo/protocolo, puerto y clave de comunicación con el responsable del equipo. Configure `ZK_COMM_PASSWORD` en el entorno del proceso, nunca en argumentos, archivos versionados ni logs. Deje registrados solo los dispositivos físicos que deban recibir lector; con `MODO_DISPOSITIVOS=real` cada terminal registrado es candidato a conexión real al iniciar el backend.
4. Ejecute primero el diagnóstico de solo lectura desde el mismo host/red del gateway: `python scripts/diagnosticar_zkteco.py --ip 10.24.0.21 --puerto 4370`. Acepta solo IP privada literal y timeout de 1–30 s. Comprueba conexión, hora, cantidad de usuarios y cantidad/fecha más reciente de marcaciones; no imprime datos personales ni cambia hora, enrola, borra, pausa ni escribe en el dispositivo. Revise localmente la salida y proteja cualquier registro de diagnóstico.
5. Verifique hora/NTP del terminal por separado con administración autorizada si el desfase no es aceptable. El script diagnostica el reloj, pero nunca lo ajusta. Confirme usuarios y última marcación contra el dispositivo mediante consola autorizada.
6. Cambie `MODO_DISPOSITIVOS=real` en el gestor de variables del piloto, reinicie API y observe salud, estado de terminal y logs por errores. Compruebe el flujo con una marcación autorizada de prueba y confirme que aparece una sola vez en API/DB. No use una marcación de una persona sin autorización.
7. Para volver a simulación, cambie `MODO_DISPOSITIVOS=simulado` y reinicie API. Preserve el respaldo y exporte logs operativos antes de cualquier cambio adicional.

El diagnóstico requiere `pyzk` de `requirements.txt`. Sus llamadas de lectura son `connect`, `get_time`, `get_users`, `get_attendance` y `disconnect`. Un resultado exitoso demuestra comunicación y lectura básica; no certifica compatibilidad de firmware, exactitud del reloj ni entrega continua de eventos.

### Locust y latencia

El perfil repetible, la mezcla de solo lectura, la rampa de 10 a 200 usuarios/15 minutos, la definición de punto de quiebre y los comandos están en [RENDIMIENTO_LOCUST.md](RENDIMIENTO_LOCUST.md). Use la herramienta en `requirements-dev.txt` y el token temporal generado por `scripts/generar_token_carga.py` en una base aislada. Para medición detallada ejecute `python scripts/medir_latencia_api.py`; guarda RTT y `X-API-Time-Ms`. Para sincronización sintética añada `--terminal-id N`: esta opción exige `TEST_DATABASE_URL` que termine en `_test`, inserta registros de prueba y mide hasta que el endpoint los hace visibles. Nunca habilite la opción contra producción ni durante carga del hardware real.

Los informes del entorno actual se encuentran pendientes: no se atribuyen latencias, throughput o cobertura que no se hayan medido contra PostgreSQL operativo.

## Cuentas de demostracion y colores del dashboard

Para revisar localmente se habilitaron las cuentas `limpieza_demo` (`operador`) y `docente_demo` (`consulta`); solicita o conserva las contrasenas entregadas en la conversacion. `operador` tiene permisos mas amplios que una cuenta exclusiva de limpieza. `consulta` puede leer datos de todo el sistema porque aun no hay filtrado por profesor. No usar estas cuentas en produccion.

Las tarjetas del dashboard muestran disponible en verde, ocupada en azul y en limpieza en ambar. Reinicia la imagen tras cambios de React con `docker compose up --build -d`.

### Perfil de consulta y acceso desde celular en desarrollo

El rol `consulta` tiene una interfaz de solo lectura con ocupacion, marcaciones, sesiones/alertas y reportes, ademas de su perfil. No ve Usuarios, Horarios, Personas ni Terminales; esos modulos quedan para admin/operador y Usuarios solo para admin. La API tambien reserva el listado/creacion de cuentas a admin. La consulta sigue viendo informacion global; no hay aislamiento por docente.

Para probar en celular, conecte celular y PC a la misma red Wi-Fi e identifique la IPv4 privada de la PC con `ipconfig`. En PowerShell, desde el proyecto, configure temporalmente `$env:HOST_BIND_IP="IP_DE_LA_PC"` y ejecute `docker compose up --build -d`; luego abra `http://IP_DE_LA_PC:8000` en el celular. El compose queda ligado a localhost por defecto y solo publica en la IP concreta cuando se configura `HOST_BIND_IP`; PostgreSQL siempre permanece en localhost. Si Windows Firewall solicita permiso, permita TCP 8000 solo en la red privada; no configure reenvio de puerto en el router ni exponga este modo de desarrollo a Internet. Si no conecta, confirme que ambos equipos esten en la misma Wi-Fi y que la red no tenga aislamiento de clientes. Para volver al acceso solo desde la PC, cierre esa PowerShell y reinicie Compose sin `HOST_BIND_IP`.
