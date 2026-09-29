"""Interfaz común y excepciones de adaptadores biométricos."""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any


class ErrorDispositivo(RuntimeError):
    """Error al conectar u operar un terminal biométrico."""


class DispositivoBiometrico(ABC):
    """Contrato común para los adaptadores físico y simulado."""

    def __init__(self, identificador: str, ip: str, puerto: int = 4370, timeout: int = 5) -> None:
        """Guarda identidad y destino de red del terminal."""
        self.identificador, self.ip, self.puerto, self.timeout = identificador, ip, puerto, timeout

    @abstractmethod
    def conectar(self) -> bool:
        """Conecta y comunica si el dispositivo está disponible."""

    @abstractmethod
    def desconectar(self) -> None:
        """Cierra la sesión y libera recursos."""

    @abstractmethod
    def obtener_marcaciones(self) -> list[dict[str, Any]]:
        """Lee y normaliza a diccionarios las marcaciones pendientes."""

    @abstractmethod
    def obtener_usuarios(self) -> list[dict[str, Any]]:
        """Lista identificadores y nombres enrolados en el terminal."""

    @abstractmethod
    def registrar_usuario(self, user_id: int, nombre: str) -> None:
        """Registra un usuario en el terminal por identificador numérico."""

    @abstractmethod
    def eliminar_usuario(self, user_id: int) -> None:
        """Elimina un usuario del terminal por identificador numérico."""

    @abstractmethod
    def sincronizar_hora(self) -> None:
        """Sincroniza el reloj del terminal con el gateway."""

    @abstractmethod
    def estado(self) -> dict[str, Any]:
        """Describe modo y disponibilidad del dispositivo."""
