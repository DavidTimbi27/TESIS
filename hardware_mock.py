from __future__ import annotations
import threading
import socket
import json
from typing import Callable, Optional


class ZKTecoMock:
    """Simula un dispositivo ZKTeco que envía eventos de marcación por TCP.

    Implementación:
    - Crea un socket TCP en background (hilo) que acepta conexiones locales.
    - Cuando el servidor recibe un JSON con {"pin": "1234", "tipo": "ENTRADA"}
      invoca el `event_handler` provisto.
    - El método `inyectar_marcacion` actúa como un cliente TCP que conecta y envía
      el evento al servidor, emulando tráfico de red desde el dispositivo.

    El uso de hilos evita bloquear el hilo principal y emula el comportamiento
    de un dispositivo que escucha y envía eventos de forma asíncrona.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 4370, event_handler: Optional[Callable] = None):
        self.host = host
        self.port = port
        self.event_handler = event_handler
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run_server, daemon=True)
        self._thread.start()

    def _run_server(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(5)
        srv.settimeout(1.0)
        try:
            while not self._stop_event.is_set():
                try:
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
                with conn:
                    data = b""
                    # Leer hasta EOF
                    while True:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                    try:
                        payload = json.loads(data.decode())
                    except Exception:
                        payload = None
                    if payload and self.event_handler:
                        # Ejecutar el handler en un hilo separado para no bloquear
                        threading.Thread(target=self.event_handler, args=(payload,), daemon=True).start()
        finally:
            srv.close()

    def inyectar_marcacion(self, pin_biometrico: str, tipo: str) -> None:
        """Conecta al servidor TCP y envía un evento JSON.

        Este método simula la llegada de un evento desde el dispositivo biométrico.
        """
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            client.connect((self.host, self.port))
            payload = json.dumps({"pin": str(pin_biometrico), "tipo": tipo})
            client.sendall(payload.encode())
        finally:
            client.close()

    def stop(self) -> None:
        self._stop_event.set()
        self._thread.join(timeout=2)
