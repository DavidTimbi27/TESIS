"""Fábrica de adaptadores configurada por MODO_DISPOSITIVOS."""

from __future__ import annotations
import os
from gateway.dispositivos.base import DispositivoBiometrico
from gateway.dispositivos.simulado import DispositivoSimulado
from gateway.dispositivos.zkteco import ZKTecoDispositivo


class DispositivoFactory:
    """Crea adaptadores según modo, sin acoplar servicios a pyzk."""

    @staticmethod
    def crear(
        identificador: str, ip: str, puerto: int = 4370, timeout: int = 5, modo: str | None = None
    ) -> DispositivoBiometrico:
        """Construye el adaptador configurado o informa un modo inválido."""
        elegido = (modo or os.getenv("MODO_DISPOSITIVOS") or "simulado").strip().lower()
        if elegido == "simulado":
            return DispositivoSimulado(identificador, ip, puerto, timeout)
        if elegido == "real":
            return ZKTecoDispositivo(identificador, ip, puerto, timeout)
        raise ValueError("MODO_DISPOSITIVOS debe ser 'simulado' o 'real'")
