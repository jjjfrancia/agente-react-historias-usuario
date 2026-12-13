"""Lectura de la entrevista con pdfplumber. Cero tokens: todo es código.

leer_pagina, buscar_en_entrevista y cita_existe son la base de la regla del agente:
una necesidad solo entra si su cita está, literal, en la página que dice.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pdfplumber

_PIE = re.compile(r'^\s*Página\s+\d+\s*$', re.MULTILINE)


def normalizar(texto: str) -> str:
    """Minúsculas, comillas y espacios unificados, para comparar citas sin depender del salto de línea."""
    t = unicodedata.normalize('NFC', texto).lower()
    t = t.replace('«', '"').replace('»', '"').replace('“', '"').replace('”', '"').replace('’', "'")
    return re.sub(r'\s+', ' ', t).strip()


class Entrevista:
    """Las páginas del PDF, leídas una sola vez."""

    def __init__(self, paginas: list[str]):
        self.paginas = paginas

    @classmethod
    def desde_pdf(cls, ruta: Path) -> 'Entrevista':
        with pdfplumber.open(str(ruta)) as pdf:
            paginas = [_PIE.sub('', p.extract_text() or '').strip() for p in pdf.pages]
        return cls(paginas)

    @property
    def total(self) -> int:
        return len(self.paginas)

    def leer_pagina(self, n: int) -> dict:
        if not 1 <= n <= self.total:
            return {'error': f'La entrevista tiene {self.total} páginas; no existe la página {n}.'}
        return {'pagina': n, 'texto': self.paginas[n - 1]}

    def buscar(self, patron: str, contexto: int = 160, maximo: int = 8) -> dict:
        """Fragmentos literales alrededor de cada coincidencia, con su página."""
        try:
            rx = re.compile(patron, re.IGNORECASE)
        except re.error as e:
            return {'error': f'Patrón inválido: {e}'}
        hallazgos = []
        for n, texto in enumerate(self.paginas, 1):
            plano = re.sub(r'\s+', ' ', texto)
            for m in rx.finditer(plano):
                ini, fin = max(0, m.start() - contexto), min(len(plano), m.end() + contexto)
                hallazgos.append({'pagina': n, 'fragmento': plano[ini:fin]})
                if len(hallazgos) >= maximo:
                    return {'patron': patron, 'hallazgos': hallazgos, 'truncado': True}
        return {'patron': patron, 'hallazgos': hallazgos, 'truncado': False}

    def cita_existe(self, cita: str, pagina: int) -> bool:
        if not cita.strip() or not 1 <= pagina <= self.total:
            return False
        return normalizar(cita) in normalizar(self.paginas[pagina - 1])
