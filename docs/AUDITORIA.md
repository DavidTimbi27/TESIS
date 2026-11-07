# Auditoría del repositorio

**Fecha:** 2026-09-28  
**Alcance:** archivos de código, configuración y recursos web presentes en la raíz y `static/`. Los PDF, la imagen, el diagrama y el DOCX de referencia se reconocieron como documentación/insumos y no se analizaron página por página porque la auditoría solicitada trata la implementación. No se ejecutaron pruebas ni se modificó código de la aplicación.

## 1. Estructura observada

```text
TESIS/
├── auth.py                 # emisión y validación de JWT
├── hardware_mock.py        # mock TCP de ZKTeco, escucha por defecto en 4370
├── main.py                 # aplicación FastAPI, API, WebSocket y montaje estático
├── models.py               # entidades SQLAlchemy y SQLite
├── simulator.py            # demo integrada, TestClient y eventos del mock
├── requirements.txt        # dependencias Python con cotas mínimas
├── README.md               # descripción y arranque actual
├── tesis.db                # base SQLite persistida
├── static/
│   ├── index.html           # shell HTML
│   ├── app.js               # aplicación cliente JavaScript sin framework/build
│   └── styles.css            # estilos responsive e identidad visual
├── docs/AUDITORIA.md        # este informe
├── __pycache__/             # bytecode generado
└── varios PDF, DOCX e imágenes # insumos/documentación académica
```

No se encontró `AGENTS.md`, manifiesto de frontend, carpeta de migraciones, tests, configuración Docker, `.env.example`, ni código fuente React. La raíz no es un repositorio Git detectable desde este entorno, por lo que no hay historial/estado Git disponible para esta revisión.

## 2. Frameworks, versiones y configuración

- Backend: FastAPI y Uvicorn; SQLAlchemy ORM; Pydantic para dos modelos de entrada; PyJWT para tokens; `requests` está declarado, pero no se observó uso en los archivos revisados.
- `requirements.txt` declara `fastapi>=0.95.0`, `uvicorn>=0.22.0`, `sqlalchemy>=1.4`, `requests>=2.0`, `PyJWT>=2.8.0`. Son mínimos, no versiones fijadas. No se pudo confirmar qué versiones están instaladas en el entorno.
- Persistencia: SQLite en `tesis.db`, ruta relativa al directorio de ejecución. No hay PostgreSQL ni Alembic/migraciones.
- Frontend: HTML, CSS y JavaScript plano servido desde `static/`; no hay React, npm, bundler, TypeScript ni router de cliente. `main.py` monta `StaticFiles` en `/`.
- Configuración: URL de BD y puerto TCP están codificados en `models.py` y `hardware_mock.py`. `auth.py` contiene `SECRET_KEY = "dev-secret-key-change-me"`. No hay carga de entorno ni plantilla `.env.example`.
- El README propone `python simulator.py` y Uvicorn con `main:app`; la interfaz se sirve con Uvicorn y presenta cuentas/PIN de demostración en el propio login.

## 3. Modelo de datos existente

`models.py` define tres entidades SQLAlchemy:

- `Usuario` (`usuarios`): `id`, `nombre`, `rol` (`ADMIN`, `DOCENTE`, `LIMPIEZA`) y `pin_biometrico` único en texto plano.
- `Aula` (`aulas`): `id`, `nombre`, `estado` (`DISPONIBLE`, `OCUPADA`, `EN_LIMPIEZA`) y `ocupante_actual_id` opcional hacia `usuarios.id`.
- `MarcacionesLog` (`marcaciones_log`): `id`, `usuario_id` nullable, `aula_id` nullable, `tipo_evento`, `timestamp`. Relaciones ORM hacia usuario y aula.

`create_tables()` crea tablas si faltan, pero no modifica tablas existentes ni versiona el esquema. El seed de `main.py` añade usuarios/aulas de demostración en el arranque y también se invoca en lecturas de aulas, usuarios y login. Hay datos de presentación de aula en `ROOM_DETAILS` en memoria, no en BD. No existe una tabla de terminales, asociación terminal-user id, persona separada de cuenta, horarios, materias, sesiones de clase, roles normalizados ni auditoría.

## 4. API y tiempo real existentes

Rutas declaradas en `main.py`:

| Método | Ruta | Comportamiento y acceso observado |
|---|---|---|
| GET | `/api/aulas` | Lista aulas y datos complementarios en memoria. Sin autenticación. |
| POST | `/api/auth/login` | Busca PIN biométrico literal y devuelve JWT más usuario. |
| GET | `/api/usuarios` | Lista usuarios, sin autenticación. |
| POST | `/api/usuarios` | Crea usuario; exige JWT cuyo rol sea `ADMIN`. |
| POST | `/api/aulas/{room_id}/limpieza/iniciar` | Inicia limpieza. Sin autenticación ni control de rol. |
| POST | `/api/aulas/{room_id}/limpieza/finalizar` | Finaliza limpieza. Sin autenticación ni control de rol. |
| WS | `/ws/aulas` | Difunde actualizaciones de estado de aula. Sin autenticación; el cliente hace polling además del WebSocket. |

No se encontró prefijo `/api/v1`, rutas CRUD de aulas/personas/terminales/horarios, consulta de marcaciones en la aplicación activa, paginación, filtros API, reportes descargables, endpoint de salud, respuestas de error uniformes, CORS configurado ni limitación de tasa. `simulator.py` crea una aplicación FastAPI local con `TestClient` y endpoints `/usuarios`, `/aulas`, `/marcaciones` y `/aulas/{id}/start_cleaning`; no son rutas montadas por `main:app` y no deben confundirse con la API que sirve la web.

`RoomUpdates` mantiene un conjunto de conexiones WebSocket en memoria y emite cambios al iniciar/finalizar limpieza. Solo el frontend de docente abre el socket. Las marcaciones TCP del mock no pasan por `main.py` ni emiten en este canal.

## 5. Interfaz, rutas y estado

- `static/index.html` tiene un contenedor `#app` y carga `styles.css` y `app.js`.
- `static/app.js` implementa login y vistas de administrador, docente y limpieza; navegación interna mediante `state.page` y funciones de renderizado, sin URL/rutas del navegador.
- Estado global manual en un objeto: usuario, token, aulas, usuarios, página, filtro, búsqueda y tareas completadas. El token vive solo en memoria y se pierde al recargar.
- Un único helper `api()` llama `fetch`, agrega `Authorization` si hay token y extrae `detail` de errores. No hay interceptores ni módulo separado de servicios.
- Tras login se cargan aulas y, para admin, usuarios. `loadData()` vuelve a pedir datos y renderiza. La vista de docente recibe WebSocket con reintento de conexión y polling de 5 segundos; el polling descarta fallos con `catch(() => {})`.
- Vistas observadas: panel de ocupación, lista/búsqueda/filtro de aulas, alta de usuarios, resumen de reportes, configuración de apariencia de institución/notificaciones (actualmente solo demostrativa), perfil de admin/docente y tareas de limpieza.
- Existe una paleta visual implementada, principalmente azul marino (`#06134f`, `#09258f` y tonos cercanos), blanco y acentos verde/rojo/dorado; la hoja contiene reglas responsive. No se identificó una guía de marca aparte para comparar colores.
- Se observan dos declaraciones de `teacherView()` y dos de `loginView()`; las segundas definiciones sustituyen a las primeras en el ámbito global. No hay tabla de marcaciones en la UI, rutas protegidas reales por rol, páginas de personas/horarios/terminales ni estados de carga generales.

## 6. Integración de dispositivo actual

`hardware_mock.py` implementa `ZKTecoMock`: abre un servidor TCP con socket en `127.0.0.1:4370`, lee JSON `{pin, tipo}` y ejecuta un handler por evento en un hilo daemon. `inyectar_marcacion()` actúa como cliente TCP. No usa `pyzk`, no mantiene usuarios/huellas ni tiene estrategia/fábrica de modo simulado/real, ni recuperación/backoff de terminal físico.

`simulator.py` orquesta una secuencia fija, siembra datos, crea un `TestClient` y registra marcaciones de demo en SQLite. Mantiene una sesión SQLAlchemy compartida entre el hilo principal y los hilos de handlers; no es una CLI con subcomandos y el formato de evento usa PIN, no `user_id` del terminal. Las marcaciones no se insertan desde el gateway web `main.py` ni actualizan su WebSocket.

## 7. Matriz de alcance del prompt

| Capacidad solicitada | Estado actual |
|---|---|
| Backend Python + API + persistencia | **Parcial:** FastAPI y SQLite funcionan como prototipo; capas y entidades son reducidas. |
| Interfaz web existente / conservar identidad | **Existe parcialmente:** UI estática con paleta institucional aproximada; no es React. |
| Login y JWT | **Parcial/inseguro:** token firmado y vencimiento de 1 hora; PIN en texto claro, clave fija, sin refresh ni rate limit. |
| Roles y control de acceso | **Parcial:** el alta valida admin; varias lecturas y acciones no están protegidas; no hay rutas protegidas frontend efectivas. |
| WebSocket de cambios | **Parcial:** actualizaciones manuales de aulas; no está unido a marcaciones ni a un indicador de conexión de terminal. |
| Simular hardware desde terminal | **Parcial:** mock TCP y script de secuencia fija; no existe `python -m gateway.simulador` ni CLI requerido. |
| Adapter simulado/real + pyzk | **Falta:** no hay ABC, fábrica, cliente pyzk, reintentos o administración por terminal. |
| PostgreSQL y migraciones | **Falta.** |
| Personas y mapeo de user_id terminal | **Falta:** usuarios tienen PIN, sin identidad separada o credencial por dispositivo. |
| Idempotencia de marcaciones y datos crudos | **Falta:** el modelo de log no conserva origen/evento crudo ni restricción única de idempotencia. |
| Aulas, horarios, materias, periodos y sesiones | **Falta:** datos de facultad/capacidad/piso/materia están parcialmente simulados en un diccionario. |
| Resolución profesor → bloque y alertas | **Falta.** |
| Importación masiva CSV/Excel | **Falta.** |
| API v1, filtros, paginación, reportes y health | **Falta.** |
| JWT robusto, bcrypt, refresh, TLS/CORS/headers/rate limit | **Falta** (salvo JWT básico); secretos de producción no externalizados. |
| Tests, lint, tipos, carga | **Falta en el árbol inspeccionado**; no hay configuración ni archivos de pruebas. |
| Docker Compose, operación documentada | **Parcial:** hay README básico, sin despliegue reproducible ni guía de cambio simulado/real. |

## 8. Deuda técnica, errores y riesgos observables

1. **Autenticación y datos sensibles:** secreto JWT público/fijo, PIN de usuario sin hash, endpoint de login sin mitigación de fuerza bruta. `/api/usuarios` GET, acciones de limpieza y WebSocket carecen de protección. Se exponen cuentas de demo/PIN conocidos en UI/README.
2. **Acceso por rol:** el backend valida rol solo al crear usuarios; cualquier cliente puede iniciar/finalizar limpieza. El frontend esconde/muestra vistas, pero eso no sustituye autorización de servidor.
3. **Persistencia y concurrencia:** ruta SQLite relativa puede apuntar a otro archivo según cwd. No hay migraciones. El mock llama handlers paralelos que usan la sesión SQLAlchemy creada en el hilo principal, lo que abre riesgos de concurrencia y de sesión no segura entre hilos. Se acumula todo el contenido recibido antes de decodificar JSON, sin límite de tamaño.
4. **Recursos y fallos de red:** si `bind()`/`listen()` falla en `_run_server`, el hilo termina con excepción no comunicada al constructor. No hay estado de conexión ni reintento del servidor. `inyectar_marcacion()` garantiza cerrar el cliente; la parada cierra el servidor tras timeout de `accept`.
5. **Errores del backend:** `simulator.py` usa `except Exception` al validar token y el polling del frontend descarta excepciones. `RoomUpdates.broadcast()` solo captura `RuntimeError`; un WebSocket roto puede impedir procesar otros clientes. El WebSocket no valida ni autentica al cliente.
6. **Diseño de API:** `seed_data()` genera escrituras en endpoints de lectura/login; IDs de usuario se calculan con `max(id)+1` y no son seguros ante escrituras simultáneas; las reglas de estado/marcación residen dentro de funciones endpoint/demo.
7. **Frontend y datos de muestra:** navegación sin router; datos de métricas (“incidentes”, “limpiezas”) son constantes o fórmulas de demostración; `searchRooms()` actualiza estado sin volver a renderizar, mientras existe `applySearch()` sin uso aparente; la lista de administración/limpieza puede tratarse como flujo real pese a ser prototipo. El HTML se construye con interpolación en `innerHTML`, por lo que nombres que incluyan contenido no confiable requieren escape para evitar XSS.
8. **Código duplicado/estructura:** vistas `teacherView()` y `loginView()` duplicadas, responsabilidades mezcladas entre seed/API/dominio y entre simulador/hardware/DB; no hay anotaciones/docstrings uniformes (notablemente en `main.py`, `models.py`, `auth.py` y `simulator.py`).
9. **Configuración operativa:** dependencias sin lock ni cotas superiores; no hay logging estructurado, manejo de secretos por entorno, HTTPS/TLS, headers seguros, CORS restringido, healthcheck ni política de respaldo/retención de SQLite.

## 9. Propuesta por etapas

1. **Decisión de alcance y límites del prototipo:** confirmar si se conserva SQLite para la primera demostración o se migra inmediatamente a PostgreSQL; fijar roles reales y separar identidad de plataforma/persona/usuario del terminal. No iniciar reescritura de la UI.
2. **Fundación de datos/configuración:** configuración por entorno, secretos externos, migraciones y esquema de terminales/personas/credenciales/marcaciones idempotentes; definir estrategia de transición desde `tesis.db`.
3. **Pipeline común y dispositivos:** contrato de dispositivo, fábrica simulado/real, CLI de simulación y un único pipeline captura-normalización-validación-persistencia-publicación, con sesión por unidad de trabajo y gestión limpia de hilos/conexiones.
4. **Dominio académico:** materias, periodos, horarios, resolución determinista de clase y sesiones/alertas, con importación CSV primero y Excel solo si se decide necesario.
5. **API y seguridad:** rutas `/api/v1`, autorización uniforme, validación, paginación/filtros, health, reportes y tiempo real; endurecer CORS, JWT, hashing, límites y despliegue TLS.
6. **Interfaz incremental:** conservar paleta y navegación útil; centralizar cliente API y estado, añadir terminales/personas/horarios/marcaciones/sesiones, estados de carga/error/vacío y accesibilidad. Acordar React solo si se justifica la migración del cliente existente.
7. **Operación y aceptación:** pruebas unitarias/integración/carga, lint/tipos, compose, README y procedimiento verificado para activar modo real. Revisar concurrencia, seguridad, errores y comentarios en español al cierre de cada etapa.

### Preguntas para cerrar el alcance antes de fases grandes

- ¿La siguiente etapa debe conservar SQLite para avanzar sobre el prototipo o hacer ya la migración a PostgreSQL con Alembic? El prompt fija PostgreSQL, pero la app actual y la base existente son SQLite.
- ¿Se implementará ahora la interfaz actual en JavaScript plano y se migrará a React después, o React es requisito inmediato aun cuando implica sustituir la estructura frontend actual?
- El modelo actual de PIN para ingreso de roles no equivale a credenciales de aplicación seguras. ¿Qué mecanismo de acceso espera la tesis para operadores web: contraseña, usuario/correo institucional u otro?

**Punto de control:** esta entrega completa solo la Fase 0. Espero la validación del informe y de las decisiones anteriores antes de empezar una fase de implementación, conforme al proceso solicitado.

## Actualización posterior: Fases 1, 2 y 3

Tras la confirmación del usuario, el repositorio ahora incluye:

- `gateway/dispositivos/`: contrato ABC, adaptador simulado con estado seguro entre hilos, adaptador pyzk, reintentos y fábrica por `MODO_DISPOSITIVOS`.
- `gateway/servicios/lector.py`: un lector con hilo y conexión por terminal real; `pipeline.py` normaliza, resuelve `persona_id`, inserta idempotentemente y ofrece notificación.
- `gateway/simulador.py`: los seis subcomandos solicitados. CLI y lectores comparten `PipelineMarcaciones`; PostgreSQL y la API detectan eventos nuevos y los publican por WebSocket.
- Modelos SQLAlchemy para aulas, terminales, personas, mapeo UID, marcaciones, roles/cuentas, refresh tokens hash, auditoría, materias, periodos, horarios, sesiones y alertas. Los modelos de la UI anterior se preservan para migración y compatibilidad.
- Alembic, PostgreSQL en Compose, guía operativa y `scripts/migrar_sqlite_postgres.py` para copiar las tres tablas legadas sin borrar SQLite.
- Pruebas unitarias del adaptador y una integración PostgreSQL de resolución/idempotencia, configurada contra una base de pruebas dedicada.

**Revisión crítica / limitaciones tras la etapa:** la conexión física pyzk no se puede probar sin un IN01-A disponible. Docker está instalado, pero su daemon no estaba activo durante esta implementación. En el entorno tampoco está instalado `pytest`, Alembic ni psycopg; `pytest tests` no pudo iniciarse por `No module named pytest`. La prueba de integración PostgreSQL queda pendiente de ejecutar con Docker activo y dependencias instaladas. Se verificaron compilación Python, creación de las 16 tablas sobre SQLite en memoria solo como comprobación estructural, importación de FastAPI y ayuda de la CLI. Estas comprobaciones no sustituyen la ejecución contra PostgreSQL.

El login y la API heredados aún no se han migrado a JWT con refresh rotativo/Bcrypt/rate limit ni a `/api/v1`; quedan para la fase de seguridad/API autorizada posteriormente. React también queda diferido. No se avanzó con lógica de la Fase 4.

## Actualización: Fases 4 y 5

### Fase 4 — Resolución de clase

- `ResolutorDeClase` vincula marcaciones de docentes con horarios vigentes por docente, aula del terminal, día local de `America/Guayaquil` y periodo activo. Usa tolerancia configurable (15 minutos por defecto).
- Los bloques solapados se resuelven de forma reproducible: menor distancia al horario nominal, inicio más temprano e ID menor. Se marca la sesión como ambigua y se genera alerta.
- Las marcaciones sin horario permanecen en `marcaciones`, originan una sesión `sin_horario` y una alerta. Las personas que no son docentes conservan la marcación y no generan sesión académica.
- El pipeline común invoca el resolutor dentro de la misma unidad de trabajo de persistencia.
- Se añadieron seis pruebas de dominio para coincidencia exacta, tolerancia, profesor en aulas distintas, solapamiento, ausencia de horario y no-docente. Corren sobre PostgreSQL de pruebas con rollback transaccional.

### Fase 5 — API y acceso

- Se incorporó `/api/v1` para autenticación, usuarios, aulas/ocupación, limpieza, terminales, personas, marcaciones, sesiones, horarios, cargas y reportes. Access JWT se devuelve en JSON; refresh opaco se guarda como hash y se rota en cookie HttpOnly.
- Las contraseñas usan bcrypt; los permisos se verifican en backend para `admin`, `operador` y `consulta`; el login tiene límite configurable por IP. El arranque rechaza secreto JWT ausente o corto.
- El frontend estático existente usa `/api/v1`, conserva la hoja de estilos/paleta y mantiene el access token en memoria. El refresco de página intenta recuperar sesión con la cookie.
- Las rutas HTTP antiguas permanecen temporalmente y están marcadas `deprecated`; el frontend ya no depende de ellas. Se añadió autenticación a las operaciones heredadas sensibles.
- Se añadieron pruebas para JWT expirado, reutilización de refresh, rol insuficiente y límite de intentos. La suite configura una base PostgreSQL cuyo nombre debe acabar en `_test` y recrea su esquema: nunca apuntar `TEST_DATABASE_URL` a producción.

### Revisión crítica y límites pendientes

- No fue posible ejecutar la suite ni validar flujos HTTP en este entorno: no están instaladas las dependencias de proyecto, el acceso de red bloqueó la instalación y el daemon Docker/PostgreSQL no está disponible. La ejecución confirmada previamente por el usuario correspondía a Fases 1–3; no se presenta como verificación de estas fases.
- La limitación de login implementada es por IP y proceso; en despliegues con varios workers/instancias se debe configurar un backend compartido de SlowAPI para que el límite sea global. En producción `COOKIE_SECURE=true` es obligatorio detrás de HTTPS.
- La rotación revoca sesiones del usuario si se reutiliza un refresh token revocado. Un cliente que envía refresh concurrente puede disparar esta defensa; el frontend debe serializar renovaciones.
- La API ofrece WebSocket compatible, pero la UI existente mantiene actualización periódica para las vistas principales. Las rutas antiguas se deben retirar después de confirmar que no hay otros consumidores.
- React permanece diferido y no se inició la Fase 6. Antes de esa fase se propone migrar módulo por módulo empezando por autenticación/cliente API, luego aulas y limpieza, después personas/terminales y finalmente horarios/marcaciones/reportes; se reutilizarán los tokens de color y tipografía definidos en `static/styles.css`.

**Punto de control:** Fases 4 y 5 implementadas en el repositorio; la verificación de integración queda pendiente de ejecutar con PostgreSQL y dependencias disponibles. No se inicia la Fase 6 hasta confirmación expresa.

## Actualización: Fase 6 — cliente React por módulos

### Módulo 1 — Base del proyecto

- Se creó `frontend/` con Vite, React Router, proveedor de autenticación, rutas protegidas y un solo cliente HTTP.
- El access JWT queda en memoria. Renovaciones simultáneas comparten una sola solicitud; la cookie HttpOnly mantiene el refresh. Los permisos de rutas se filtran por rol y el backend conserva la autorización definitiva.
- El build de React se sirve en `/` cuando `frontend/dist` existe; `static/` sigue presente como respaldo/cliente anterior. Docker compila React en etapa Node y copia el build a la etapa FastAPI.
- **Revisión crítica:** las pruebas cubren envío/error de login y protección de ruta. En desarrollo Vite hace proxy de `/api` con soporte WebSocket; detrás de proxy externo hay que configurar correctamente el upgrade de WebSocket.

### Módulo 2 — Dashboard de ocupación

- La vista consulta `/api/v1/ocupacion`, presenta ocupación por aula y estado/cantidad de terminales. Escucha `/api/v1/ws/eventos`, se reconecta con espera incremental y refresca el snapshot periódicamente para cambios de estado de terminal que no produzcan una marcación.
- **Revisión crítica:** los mensajes WebSocket actuales de backend notifican marcaciones y alertas; los estados de terminal no tienen un evento dedicado. El sondeo cada 15 segundos completa esa observabilidad sin sustituir el canal de tiempo real. Se añadieron pruebas del render de ocupación y estado de terminales.

### Módulo 3 — Marcaciones

- Tabla accesible con filtros temporales, aula, persona y materia; páginas de 25 registros y descargas CSV/PDF usando el token común.
- **Revisión crítica:** la API no ofrece totales ni cursor, de modo que el control «siguiente» infiere disponibilidad al recibir una página completa. Los reportes conservan los filtros temporales; la exportación no pagina y puede producir archivos grandes según el volumen.

### Módulo 4 — Sesiones y alertas

- Se añadieron `/api/v1/alertas` con paginación y vistas separadas para sesiones, alertas, horarios sin asignación y solapamientos.
- **Revisión crítica:** el endpoint devuelve las alertas más recientes y aún no existe operación para marcarlas como atendidas/resueltas. La vista lo indica como una bandeja de revisión, no como gestión de ciclo de vida.

### Módulo 5 — Horarios, personas y terminales

- Horarios incluyen CRUD, selección de catálogos y carga CSV; personas incluyen listado paginado y alta; terminales incluyen listado y alta solo para administración.
- Se exponen catálogos de lectura `/api/v1/materias` y `/api/v1/periodos` para construir formularios de horario.
- **Revisión crítica:** la gestión de personas/terminales llega a consulta y alta porque la API no tiene edición ni baja para esas entidades. El CSV usa la unidad transaccional del backend: una fila inválida rechaza el lote completo. No se añadieron altas de materias/periodos en la UI.

### Diseño, pruebas y límite de fase

Se reutilizaron los colores institucionales presentes en el frontend anterior (azul profundo `#06134f`, azul `#09258f`, fondo claro, verde de acción) y se prepararon estados de carga, error y vacío, diseños responsivos y controles con foco visible/etiquetas accesibles. El frontend antiguo permanece completo en `static/` y el servidor lo elige cuando el build React no está presente; no se eliminó.

Se incorporaron pruebas de componentes de login, autorización por ruta y dashboard. La validación de build y Vitest depende de npm; la integración HTTP/WebSocket real y Playwright no se ejecutaron en este entorno. El cierre de la Fase 6 queda condicionado a que las dependencias npm se instalen y pasen `npm test`/`npm run build`, y a la validación del usuario en su entorno PostgreSQL.

**Revisión crítica global:** la solución cubre las pantallas solicitadas, pero la cobertura de pruebas es de componentes y no de navegador/contrato. WebSocket está conectado, aunque los cambios silenciosos de terminal se reflejan en hasta 15 segundos. Usuarios y terminales aún no disponen de CRUD completo por falta de endpoints de edición/borrado. La UI anterior se conserva para comparación y reversión.

**Punto de control:** Fase 6 implementada para revisión; no se inició Fase 7. El frontend anterior no se retiró. Esperar confirmación del usuario para su retirada.

**Verificación final de la Fase 6:** se instaló el lockfile npm y se ejecutaron `npm test` (3 archivos, 4 pruebas aprobadas) y `npm run build` (build Vite completado). Esta verificación reemplaza la mención anterior de que dependían de instalar paquetes. No se probó el flujo completo contra FastAPI/PostgreSQL desde navegador ni se ejecutó Playwright; no se afirma esa cobertura. La versión React compilada queda en `frontend/dist` y `static/` sigue intacta.

**Ampliación de paridad del cliente anterior:** el dashboard React ya incluye búsqueda/filtro de aulas y acciones de iniciar/finalizar limpieza para admin/operador; se añadieron gestión de usuarios (solo admin), perfil y resumen/reportes. La vista «Configuración» antigua solo mostraba opciones locales sin persistencia ni endpoint: no se migró como operación real. Aun así, `static/` permanece íntegro como respaldo, según lo pedido.

**Ajuste posterior de exportaciones:** CSV/PDF ahora aceptan los mismos filtros de fecha, aula, persona y materia que la tabla. El cliente envía las selecciones activas para que el archivo descargado corresponda a la consulta visible.

## Fase 7 — calidad, pruebas y operación

### Entregado

- Perfil Locust de solo lectura con subida lineal de 10 a 200 usuarios en 900 s, mezcla de endpoints y exportación de CSV/HTML. El resumidor calcula throughput, p50/p95/p99, tasa de error, concurrencia máxima y detecta el primer punto con tres muestras sucesivas sobre p95 200 ms o error 1%.
- `scripts/medir_latencia_api.py` separa RTT del cliente y `X-API-Time-Ms` de FastAPI; la sincronización sintética sigue el pipeline y exige una base `_test`.
- Docker usa compilación por etapas (Vite/Node y Python), usuario no root, healthchecks y configuraciones separadas de desarrollo/piloto. El piloto publica Nginx TLS y no expone PostgreSQL.
- Se documentó la confianza correcta de IP cliente para rate limit (Nginx sobrescribe XFF, Uvicorn confía en la IP fija del proxy) y topología VLAN/ACL con diagrama en `docs/RED_VLAN_ACLS.md`.
- Se agregó diagnóstico ZKTeco de solo lectura con comprobaciones de conexión, hora, usuarios y marcaciones, más procedimiento de activación/rollback en la guía operativa.
- Ruff pasa; mypy pasa sobre 25 archivos Python. ESLint, 4 pruebas Vitest y build Vite pasan. La configuración obliga a usar credenciales PostgreSQL de pruebas proporcionadas por entorno y elimina credenciales predeterminadas de `alembic.ini`; los usuarios demo solo se crean en `APP_ENV=development`.
- Escaneo actual: npm audit reporto cero advisories en 240 dependencias. pip-audit detecto pytest 8.4.2 afectado por PYSEC-2026-1845; se actualizo el requisito a pytest >=9.0.3 y el entorno a 9.1.1. El segundo escaneo completo de requirements-dev.txt termino sin vulnerabilidades conocidas. Falta generar un lockfile Python reproducible.

### Resultados medidos y limites

La barrera inicial del daemon fue resuelta al iniciar Docker Desktop. La API y PostgreSQL 16 quedaron saludables, se construyo la imagen multi-etapa, pytest termino 15/15 y Locust completo los 15 minutos. El resumen medido esta en docs/resultados_carga/; estos valores son de loopback/desarrollo y no validan el piloto TLS ni hardware real.

### Segunda revisión crítica: riesgos pendientes

1. **Dependencias Python sin lockfile e imagen:** pip-audit -r requirements-dev.txt y npm audit no reportaron advisories. Las dependencias Python usan rangos sin lockfile. Docker Scout no se ejecuto: la revision automatica rechazo enviar metadatos/capas de la imagen a un servicio externo; el escaneo de imagen queda pendiente de autorizacion explicita.
2. **Perfil piloto sin ensayo real:** certificados, DNS, renovación TLS, redes/NAT, colisión de subred Docker, firewall/VLAN y restauración desde backup deben validarse en la infraestructura de destino. Nginx usa la IP fuente observada directamente; un balanceador requiere configuración de confianza explícita.
3. **Hardware no conectado:** diagnóstico y modo real no se validaron contra un ZKTeco físico. El diagnóstico confirma lecturas básicas y no sustituye ensayo de firmware, sincronización continua ni pruebas de carga sobre equipo real.
4. **SLO y capacidad del piloto:** en el host de desarrollo se midieron p95 interno API < 4 ms, sincronizacion p95 30,340 ms y la rampa de 200 usuarios sin quiebre. Repetir en staging con TLS/red y recursos del despliegue antes de afirmar capacidad productiva.
5. **Dependencias front-end flotantes:** `package.json` declara `latest`; `package-lock.json` fija el estado instalado para `npm ci`, pero una reinstalación que regenere versiones puede cambiar el conjunto. Mantener lockfile revisado y automatizar escaneo periódico.
6. **Cobertura funcional pendiente:** pytest paso 15/15 con 51% global; React tiene cuatro pruebas de componentes, sin recorrido end-to-end del navegador. Con multiples workers, el rate limit en memoria por proceso requiere almacenamiento compartido. La app tambien emite avisos deprecados por los handlers `on_event` de FastAPI y la opcion `prepend_sys_path` de Alembic; no bloquean el uso actual.

### Respaldo del cliente previo

Se creo la etiqueta Git verificable `frontend-legacy-v2.2.0`; se comprobaron los tres archivos de `static/` en esa etiqueta y despues se retiro el cliente legado del arbol activo.

**Punto de control:** Fase 7 revisada y probada en el entorno local. No se inicia una Fase 8; siguen pendientes la validacion en staging con TLS y la prueba de hardware fisico.

**Comprobacion de dependencias y cobertura:** `pip-audit -r requirements-dev.txt` y `npm audit` terminaron sin vulnerabilidades conocidas. Un primer intento de pytest se bloqueo por PostgreSQL apagado; despues de iniciar el stack, 15/15 pruebas pasaron y Coverage registro 51% global. Detalle en docs/COBERTURA_PRUEBAS.md.

**Resultados obtenidos al levantar el stack:** Docker Desktop/PostgreSQL 16 y API fueron iniciados y se comprobaron saludables. La suite PostgreSQL termino con 15/15 pruebas aprobadas y cobertura total de 51%; se corrigieron dos verificaciones de alertas para respetar `autoflush=False`. Locust ejecuto la rampa completa, alcanzo 200 usuarios y obtuvo 73.109 solicitudes, 0 errores, 81,29 solicitudes/s, p50 9 ms, p95 33 ms y p99 66 ms; el punto de quiebre no se alcanzo segun el umbral acordado. Medicion interna: p95 FastAPI de ocupacion 3,903 ms; sincronizacion pipeline-base-API, diez muestras, promedio 17,496 ms y p95 30,340 ms. Informes/CSV/HTML y entorno estan en `docs/resultados_carga/`. La API se restauro a la base de desarrollo y se borraron las cuentas/terminales temporales.

## Cuentas demo para revision visual

Se crearon en la base `gateway` dos cuentas de desarrollo para revisar pantallas. `limpieza_demo` utiliza el rol real `operador`, que permite iniciar/finalizar limpieza, pero tambien habilita otras operaciones. `docente_demo` utiliza el rol real `consulta` y tiene lectura de los datos del sistema; no existe aislamiento de datos por profesor. Las contrasenas se entregaron en la conversacion, se guardan con bcrypt y no se incluyen en el repositorio. No usar estas cuentas fuera de desarrollo.

En el dashboard React, el estado disponible se indica en verde institucional, ocupado en azul institucional y en limpieza en ambar, tanto en la franja lateral de la tarjeta como en la zona de estado. ESLint, las cuatro pruebas Vitest y el build pasaron; la imagen Docker fue reconstruida, esta saludable y sirve el CSS actualizado.

### Correccion del filtro y colores por estado

En la verificacion visual se encontro un desajuste del contrato: PostgreSQL/AulaState almacena valores en mayusculas, pero Dashboard compara y representa `disponible`, `ocupada` y `en_limpieza` en minusculas. La serializacion de aulas en `/api/v1` ahora normaliza el valor a minusculas para dashboard, CRUD y eventos relacionados. Se agrego una prueba unitaria del contrato. La API Docker reconstruida quedo saludable y una consulta autenticada de `/api/v1/ocupacion` devolvio 3 aulas por cada uno de los tres estados canonicos. Pruebas Vitest (4) y build Vite pasaron. La ejecucion de pytest local no fue posible porque esta sesion no tiene definida `TEST_DATABASE_URL`; queda ejecutar la prueba backend con la base PostgreSQL dedicada `*_test`.

### Restriccion de altas de personas

La creacion de registros del directorio queda reservada al rol admin tanto en la API como en el formulario React. Los roles operador y consulta conservan la lectura; operador mantiene las acciones de limpieza. Se agrego una prueba de seguridad que exige HTTP 403 al operador al intentar el alta. Pendiente ejecutar pytest contra PostgreSQL dedicado en un entorno con TEST_DATABASE_URL.
