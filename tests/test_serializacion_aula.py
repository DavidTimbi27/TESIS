"""Contrato de estados que consume el frontend React."""

from gateway.api.v1 import _serializar_aula
from models import Aula, AulaState


def test_estado_de_aula_se_publica_en_minusculas():
    aula = Aula(id=7, nombre="Aula de prueba", estado=AulaState.EN_LIMPIEZA)

    assert _serializar_aula(aula)["estado"] == "en_limpieza"
