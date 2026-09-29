"""Prueba HTTP escalonada del gateway; requiere un JWT temporal de carga."""

from __future__ import annotations

import os

from locust import HttpUser, LoadTestShape, between, task


class UsuarioGateway(HttpUser):
    """Ejecuta lecturas realistas sin saturar deliberadamente el login."""

    wait_time = between(0.8, 2.0)

    def on_start(self) -> None:
        """Instala un token temporal compartido por el experimento aislado."""
        token = os.getenv("LOCUST_BEARER_TOKEN")
        if not token:
            raise RuntimeError("Defina LOCUST_BEARER_TOKEN con un token temporal de carga")
        self.client.headers.update({"Authorization": f"Bearer {token}"})

    @task(5)
    def ocupacion_aulas(self) -> None:
        """Mide lectura habitual del dashboard por todas las aulas."""
        self.client.get("/api/v1/ocupacion", name="GET /api/v1/ocupacion")

    @task(3)
    def marcaciones_paginadas(self) -> None:
        """Mide la página inicial del histórico de asistencia."""
        self.client.get("/api/v1/marcaciones?pagina=1&tamano=50", name="GET /api/v1/marcaciones")

    @task(1)
    def sesiones_y_alertas(self) -> None:
        """Incluye consultas del módulo académico en la mezcla de carga."""
        self.client.get("/api/v1/sesiones-clase", name="GET /api/v1/sesiones-clase")
        self.client.get("/api/v1/alertas?pagina=1&tamano=50", name="GET /api/v1/alertas")

    @task(1)
    def salud_api_y_base(self) -> None:
        """Incluye el healthcheck de API/PostgreSQL en la medición."""
        self.client.get("/api/v1/health", name="GET /api/v1/health")


class RampaQuinceMinutos(LoadTestShape):
    """Aumenta linealmente de 10 a 200 usuarios virtuales durante 900 s."""

    duracion_segundos = 15 * 60
    usuarios_iniciales = 10
    usuarios_finales = 200

    def tick(self) -> tuple[int, float] | None:
        """Devuelve el objetivo del segundo actual; la llegada es gradual."""
        transcurrido = self.get_run_time()
        if transcurrido > self.duracion_segundos:
            return None
        fraccion = min(transcurrido / self.duracion_segundos, 1.0)
        objetivo = round(self.usuarios_iniciales + (self.usuarios_finales - self.usuarios_iniciales) * fraccion)
        return objetivo, 1.0
