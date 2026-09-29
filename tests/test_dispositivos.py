"""Pruebas unitarias de la conducta del adaptador simulado."""

from datetime import datetime, timezone
import pytest
from gateway.dispositivos import DispositivoFactory, DispositivoSimulado


def test_fabrica_selecciona_modo_simulado() -> None:
    """La fábrica construye implementación simulada sin dependencia física."""
    assert isinstance(DispositivoFactory.crear("t1", "127.0.0.1", modo="simulado"), DispositivoSimulado)


def test_simulador_registra_y_elimina_usuarios() -> None:
    """Los usuarios se consultan y se eliminan por su UID de terminal."""
    dispositivo = DispositivoSimulado("t1", semilla=3)
    dispositivo.registrar_usuario(42, "Ana Pérez")
    assert dispositivo.obtener_usuarios() == [{"user_id": 42, "nombre": "Ana Pérez"}]
    dispositivo.eliminar_usuario(42)
    assert dispositivo.obtener_usuarios() == []


def test_simulador_retorna_marcacion_reproducible() -> None:
    """El generador conserva la fecha y el usuario del evento añadido."""
    dispositivo = DispositivoSimulado("t1", semilla=3)
    fecha = datetime(2026, 9, 28, tzinfo=timezone.utc)
    evento = dispositivo.agregar_marcacion(42, "entrada", fecha)
    assert evento["timestamp"] == fecha
    assert dispositivo.obtener_marcaciones()[0]["user_id"] == 42


def test_fabrica_rechaza_modo_desconocido() -> None:
    """Un modo mal configurado falla pronto con mensaje explícito."""
    with pytest.raises(ValueError, match="MODO_DISPOSITIVOS"):
        DispositivoFactory.crear("t1", "localhost", modo="otro")
