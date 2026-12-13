"""Convierte datos/entrevista_simulada.md en datos/entrevista_pos.pdf.

    py -3.14 generar_pdf.py

El PDF es el insumo del agente: el agente lo lee con pdfplumber y cita sus páginas.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fpdf import FPDF

AQUI = Path(__file__).resolve().parent
ORIGEN = AQUI / 'datos' / 'entrevista_simulada.md'
DESTINO = AQUI / 'datos' / 'entrevista_pos.pdf'


class _Pdf(FPDF):
    def footer(self) -> None:
        self.set_y(-15)
        self.set_font('Helvetica', 'I', 9)
        self.cell(0, 10, f'Página {self.page_no()}', align='C')


def _parrafo(pdf: FPDF, linea: str) -> None:
    """Las intervenciones «PO:» y «Rosa:» llevan el hablante en negrita."""
    hablante, sep, resto = linea.partition(':')
    if sep and hablante in ('PO', 'Rosa'):
        pdf.set_font('Helvetica', 'B', 11)
        pdf.write(6, f'{hablante}:')
        pdf.set_font('Helvetica', '', 11)
        pdf.write(6, resto)
    else:
        pdf.set_font('Helvetica', '', 11)
        pdf.write(6, linea)
    pdf.ln(9)


def construir(origen: Path = ORIGEN, destino: Path = DESTINO) -> Path:
    pdf = _Pdf(format='A4')
    pdf.set_margins(22, 20, 22)
    pdf.set_auto_page_break(True, margin=22)
    pdf.add_page()
    for linea in origen.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if not linea:
            continue
        if linea.startswith('# '):
            pdf.set_font('Helvetica', 'B', 16)
            pdf.multi_cell(0, 8, linea[2:])
            pdf.ln(3)
        elif linea.startswith('## '):
            pdf.ln(2)
            pdf.set_font('Helvetica', 'B', 13)
            pdf.multi_cell(0, 7, linea[3:])
            pdf.ln(2)
        else:
            _parrafo(pdf, linea)
    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(destino))
    return destino


if __name__ == '__main__':
    ruta = construir()
    print(f'PDF generado: {ruta}')
    sys.exit(0)
