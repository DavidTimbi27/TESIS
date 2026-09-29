"""Hilo de captura independiente y cierre ordenado por terminal."""

from __future__ import annotations
import logging
import threading
from typing import Callable
from gateway.dispositivos.base import DispositivoBiometrico
from gateway.servicios.pipeline import PipelineMarcaciones

logger = logging.getLogger(__name__)


class LectorTerminal:
    """Lee asistencias en un hilo dedicado y las pasa al pipeline compartido."""

    def __init__(
        self,
        terminal_id: int,
        dispositivo: DispositivoBiometrico,
        pipeline: PipelineMarcaciones,
        intervalo: float = 3.0,
        al_cambiar_estado: Callable[[int, bool], None] | None = None,
    ) -> None:
        """Guarda dependencias y prepara señal para una parada limpia."""
        self.terminal_id, self.dispositivo, self.pipeline = terminal_id, dispositivo, pipeline
        self.intervalo, self.al_cambiar_estado = intervalo, al_cambiar_estado
        self._detener = threading.Event()
        self._hilo = threading.Thread(target=self._ejecutar, name=f"terminal-{terminal_id}", daemon=True)

    def iniciar(self) -> None:
        """Arranca el trabajador si aún no está ejecutándose."""
        if not self._hilo.is_alive():
            self._hilo.start()

    def detener(self, timeout: float = 30.0) -> None:
        """Solicita detención, espera el hilo y libera la conexión."""
        self._detener.set()
        if self._hilo.is_alive():
            self._hilo.join(timeout)
        self.dispositivo.desconectar()

    def _ejecutar(self) -> None:
        """Reconecta y sondea en ciclos acotados hasta solicitar cierre."""
        while not self._detener.is_set():
            try:
                conectado = self.dispositivo.conectar()
                if self.al_cambiar_estado:
                    self.al_cambiar_estado(self.terminal_id, conectado)
                if conectado:
                    for evento in self.dispositivo.obtener_marcaciones():
                        self.pipeline.procesar(self.terminal_id, evento)
                self._detener.wait(self.intervalo)
            except Exception as exc:
                logger.exception("Fallo leyendo terminal %s: %s", self.terminal_id, exc)
                if self.al_cambiar_estado:
                    self.al_cambiar_estado(self.terminal_id, False)
                self.dispositivo.desconectar()
                self._detener.wait(self.intervalo)
        self.dispositivo.desconectar()


class GestorLectores:
    """Administra un trabajador y una sesión de dispositivo por terminal."""

    def __init__(self) -> None:
        """Crea el registro de hilos administrados por la aplicación."""
        self._lectores: dict[int, LectorTerminal] = {}
        self._bloqueo = threading.Lock()

    def agregar(self, lector: LectorTerminal) -> None:
        """Registra e inicia un lector, evitando duplicar ID de terminal."""
        with self._bloqueo:
            if lector.terminal_id in self._lectores:
                raise ValueError("Ya existe un lector para este terminal")
            self._lectores[lector.terminal_id] = lector
            lector.iniciar()

    def detener_todos(self) -> None:
        """Detiene ordenadamente cada lector registrado."""
        with self._bloqueo:
            lectores = list(self._lectores.values())
        for lector in lectores:
            lector.detener()
        with self._bloqueo:
            self._lectores.clear()
