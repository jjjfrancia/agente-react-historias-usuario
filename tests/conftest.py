import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from tools.backlog import Estado  # noqa: E402
from tools.lectura import Entrevista  # noqa: E402

PAGINAS = [
    'PO: ¿Qué le gustaría?\nRosa: Que sea rápido. Eso es lo principal.\nQuiero que pasen el código de barras y salga el precio solo.',
    'Rosa: Quiero que el sistema me diga cuánto debería haber en efectivo.\nQue quede anotado, con el nombre de quién cerró.',
]


@pytest.fixture
def estado() -> Estado:
    return Estado(entrevista=Entrevista(list(PAGINAS)))


class LlmGuionado:
    """Doble del modelo para pruebas unitarias: devuelve respuestas en orden y guarda lo que recibió."""

    def __init__(self, respuestas: list[dict]):
        self.respuestas = list(respuestas)
        self.recibido: list[tuple[str, str]] = []

    def __call__(self, system: str, usuario: str) -> dict:
        self.recibido.append((system, usuario))
        return self.respuestas.pop(0)
