"""Adaptador pyzk para terminales ZKTeco en TCP/4370."""

from __future__ import annotations
import logging
import random
import time
from datetime import datetime
from typing import Any
from gateway.dispositivos.base import DispositivoBiometrico, ErrorDispositivo

logger = logging.getLogger(__name__)


class ZKTecoDispositivo(DispositivoBiometrico):
    """Controla sesiones pyzk con reintentos y cierre explícito."""

    def __init__(self, identificador: str, ip: str, puerto: int = 4370, timeout: int = 5, intentos: int = 4) -> None:
        """Prepara los parámetros sin conectarse hasta que se solicite."""
        super().__init__(identificador, ip, puerto, timeout)
        self.intentos = intentos
        self._zk: Any = None
        self._conexion: Any = None
        self._conectado = False

    def conectar(self) -> bool:
        """Conecta por pyzk y aplica backoff exponencial limitado con jitter."""
        if self._conectado:
            return True
        try:
            from zk import ZK
        except ImportError as exc:
            raise ErrorDispositivo("Instale pyzk para activar terminales reales") from exc
        self._zk = ZK(self.ip, port=self.puerto, timeout=self.timeout, password=0, force_udp=False, ommit_ping=True)
        for intento in range(self.intentos):
            try:
                self._conexion = self._zk.connect()
                self._conectado = True
                return True
            except Exception as exc:
                if intento + 1 == self.intentos:
                    logger.warning("No se pudo conectar %s: %s", self.identificador, exc)
                    self._conectado = False
                    return False
                time.sleep(min(0.5 * 2**intento + random.random() * 0.2, 8.0))
        return False

    def _sesion(self) -> Any:
        """Recupera conexión caída una vez con el ciclo de reintentos configurado."""
        if not self._conectado and not self.conectar():
            raise ErrorDispositivo(f"Terminal {self.identificador} fuera de línea")
        return self._conexion

    def _ejecutar(self, operacion: Any) -> Any:
        """Reintenta una operación una vez tras invalidar una conexión rota."""
        try:
            return operacion(self._sesion())
        except Exception:
            self.desconectar()
            return operacion(self._sesion())

    def desconectar(self) -> None:
        """Cierra la sesión incluso si pyzk falla durante disconnect."""
        try:
            if self._conexion is not None:
                self._conexion.disconnect()
        except Exception as exc:
            logger.warning("Fallo al cerrar %s: %s", self.identificador, exc)
        finally:
            self._conexion, self._conectado = None, False

    def obtener_marcaciones(self) -> list[dict[str, Any]]:
        """Lee asistencias y conserva tipo de verificación crudo."""
        filas = self._ejecutar(lambda conexion: conexion.get_attendance())
        return [
            {
                "user_id": int(f.user_id),
                "timestamp": f.timestamp,
                "status": getattr(f, "status", None),
                "punch": getattr(f, "punch", None),
            }
            for f in filas
        ]

    def obtener_usuarios(self) -> list[dict[str, Any]]:
        """Lista identidades de usuario presentes en el dispositivo."""
        filas = self._ejecutar(lambda conexion: conexion.get_users())
        return [{"user_id": int(u.uid), "nombre": str(u.name)} for u in filas]

    def registrar_usuario(self, user_id: int, nombre: str) -> None:
        """Registra una cuenta por UID; el enrolamiento de huella es presencial."""
        self._ejecutar(lambda conexion: conexion.set_user(uid=int(user_id), name=nombre, user_id=str(user_id)))

    def eliminar_usuario(self, user_id: int) -> None:
        """Elimina una cuenta local del dispositivo por UID."""
        self._ejecutar(lambda conexion: conexion.delete_user(uid=int(user_id)))

    def sincronizar_hora(self) -> None:
        """Ajusta el reloj ZKTeco a la hora local del gateway."""
        self._ejecutar(lambda conexion: conexion.set_time(datetime.now()))

    def estado(self) -> dict[str, Any]:
        """Devuelve conectividad actual del adaptador real."""
        return {
            "id": self.identificador,
            "ip": self.ip,
            "puerto": self.puerto,
            "modo": "real",
            "conectado": self._conectado,
        }
