"""Adaptador determinista con usuarios y marcaciones sin hardware."""

from __future__ import annotations
import random
import threading
from datetime import datetime, timezone
from typing import Any
from gateway.dispositivos.base import DispositivoBiometrico


class DispositivoSimulado(DispositivoBiometrico):
    """Mantiene en memoria la conducta básica de un terminal de asistencia."""

    def __init__(
        self,
        identificador: str,
        ip: str = "127.0.0.1",
        puerto: int = 4370,
        timeout: int = 5,
        semilla: int | None = None,
    ) -> None:
        """Prepara estado y bloqueo para llamadas simultáneas."""
        super().__init__(identificador, ip, puerto, timeout)
        self._azar = random.Random(semilla)
        self._usuarios: dict[int, str] = {}
        self._marcaciones: list[dict[str, Any]] = []
        self._conectado = False
        self._bloqueo = threading.RLock()

    def conectar(self) -> bool:
        """Marca el terminal simulado como conectado."""
        with self._bloqueo:
            self._conectado = True
        return True

    def desconectar(self) -> None:
        """Desconecta sin borrar usuarios ni eventos capturados."""
        with self._bloqueo:
            self._conectado = False

    def agregar_marcacion(self, user_id: int, tipo: str | None = None, fecha: datetime | None = None) -> dict[str, Any]:
        """Genera una marcación realista y la agrega al registro local."""
        with self._bloqueo:
            evento = {
                "user_id": int(user_id),
                "timestamp": fecha or datetime.now(timezone.utc),
                "status": tipo or self._azar.choice([0, 1]),
                "punch": 0,
                "metodo_verificacion": self._azar.choice(["huella", "rostro", "clave"]),
            }
            self._marcaciones.append(evento)
            return dict(evento)

    def generar_marcacion_aleatoria(self) -> dict[str, Any]:
        """Elige una persona enrolada y registra su asistencia simulada."""
        with self._bloqueo:
            if not self._usuarios:
                raise ValueError("Enrole al menos un usuario para generar marcaciones")
            return self.agregar_marcacion(self._azar.choice(list(self._usuarios)))

    def obtener_marcaciones(self) -> list[dict[str, Any]]:
        """Devuelve una copia independiente de eventos capturados."""
        with self._bloqueo:
            return [dict(fila) for fila in self._marcaciones]

    def obtener_usuarios(self) -> list[dict[str, Any]]:
        """Lista usuarios simulados ordenados por identificador."""
        with self._bloqueo:
            return [{"user_id": uid, "nombre": nombre} for uid, nombre in sorted(self._usuarios.items())]

    def registrar_usuario(self, user_id: int, nombre: str) -> None:
        """Enrola un usuario en el estado local del terminal."""
        with self._bloqueo:
            self._usuarios[int(user_id)] = nombre

    def eliminar_usuario(self, user_id: int) -> None:
        """Elimina un usuario sin alterar las marcaciones históricas."""
        with self._bloqueo:
            self._usuarios.pop(int(user_id), None)

    def sincronizar_hora(self) -> None:
        """No requiere acción porque el simulador usa el reloj del host."""
        return None

    def estado(self) -> dict[str, Any]:
        """Describe dirección y disponibilidad actual del simulador."""
        with self._bloqueo:
            return {
                "id": self.identificador,
                "ip": self.ip,
                "puerto": self.puerto,
                "modo": "simulado",
                "conectado": self._conectado,
            }
