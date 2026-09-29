"""Adaptadores intercambiables de terminal biométrico."""

from gateway.dispositivos.base import DispositivoBiometrico, ErrorDispositivo
from gateway.dispositivos.fabrica import DispositivoFactory
from gateway.dispositivos.simulado import DispositivoSimulado
from gateway.dispositivos.zkteco import ZKTecoDispositivo

__all__ = [
    "DispositivoBiometrico",
    "DispositivoFactory",
    "DispositivoSimulado",
    "ErrorDispositivo",
    "ZKTecoDispositivo",
]
