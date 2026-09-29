# Gateway Biométrico - Simulación Backend

Proyecto de tesis: "Diseño e implementación de gateway e interfaz web para integrar centralmente dispositivos biométricos en posgrado" — backend de simulación.

Contenido principal:

- `models.py` - Modelos SQLAlchemy: `Usuario`, `Aula`, `MarcacionesLog`.
- `auth.py` - Autenticación con `PyJWT` (clave de desarrollo en `SECRET_KEY`).
- `hardware_mock.py` - `ZKTecoMock`: servidor TCP en un hilo que recibe eventos JSON y llama a un handler.
- `simulator.py` - Script orquestador que crea datos, expone endpoints FastAPI (simulados por `TestClient`) y ejecuta la línea de tiempo solicitada.
- `requirements.txt` - Dependencias.

Cómo ejecutar (Windows / PowerShell):

1. Crear e instalar dependencias (recomendado en virtualenv):

```bash
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
```

2. Ejecutar la simulación:

```bash
python simulator.py
```

Qué hace la simulación:

- Población inicial de usuarios (`ADMIN`, `DOCENTE`, `LIMPIEZA`) y `Aula 101`.
- Genera token JWT (usando `PyJWT`) para la Sra. Rosa (rol `LIMPIEZA`) e imprime el token.
- Simula eventos de huella enviando JSONs al `ZKTecoMock` por TCP; el mock corre en un hilo separado para no bloquear el proceso principal.
- Actualiza la base de datos (SQLite `tesis.db`) con entradas y salidas en `marcaciones_log`.
- Simula una petición HTTP protegida por JWT para iniciar limpieza (endpoint `/aulas/{aula_id}/start_cleaning`).
- Muestra una alerta cuando un `pin` no registrado intenta marcar.

Endpoints REST incluidos (simulados con `TestClient` dentro de `simulator.py`):

- `GET /usuarios` - Lista usuarios.
- `GET /aulas` - Lista aulas.
- `GET /marcaciones` - Lista marcaciones registradas.
- `POST /aulas/{aula_id}/start_cleaning` - Marca un aula como `EN_LIMPIEZA` (requiere token JWT con rol `LIMPIEZA`).

Notas de seguridad y producción:

- `auth.py` usa una `SECRET_KEY` fija para desarrollo. En producción usar un secreto seguro, rotación de claves y HTTPS.
- Los tokens se verifican con `PyJWT` (HS256). En producción, considere usar claves más largas y algoritmos apropiados.
- La implementación del `ZKTecoMock` emula TCP y hilos para facilitar pruebas sin hardware. El handler de eventos puede adaptarse para enviar mensajes por WebSocket o almacenar en una cola.

Hilos y simulación del hardware:

- `ZKTecoMock` crea un socket TCP que corre en un hilo daemon. Cada conexión entrante se procesa y desencadena el `event_handler` en su propio hilo corto — esto imita cómo un dispositivo físico enviaría eventos de red al gateway sin bloquear la ejecución principal del servidor.

Si deseas, puedo:

- Añadir endpoints CRUD completos para usuarios y aulas.
- Proteger los endpoints con dependencias role-based más formales.
- Implementar WebSocket broadcast para notificar al frontend en tiempo real.

## Interfaz web

La interfaz responsive para administrador, docente y personal de limpieza se
sirve con FastAPI y usa los mismos modelos SQLite existentes.

```bash
"C:\Users\User\AppData\Local\Programs\Python\Python312\python.exe" -m uvicorn main:app --reload
```

Abra `http://127.0.0.1:8000`. Los botones **Admin**, **Docente** y
**Limpieza** del dashboard permiten revisar cada experiencia. Las acciones de
limpieza actualizan el estado correspondiente en `tesis.db`.

## Implementación vigente

El backend vigente usa PostgreSQL y Alembic; la guía de Compose, CLI del simulador y migración desde SQLite está en [docs/GUIA_OPERACION.md](docs/GUIA_OPERACION.md). Las instrucciones anteriores de SQLite y `simulator.py` describen el prototipo histórico.
