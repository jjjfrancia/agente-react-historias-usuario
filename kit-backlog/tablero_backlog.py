"""Tablero web del Product Backlog: lo genera a partir de los archivos de Scrum del proyecto.

    py -3.14 tablero_backlog.py                 ->  tablero/index.html

Lee:
- scrum/product-goal.md y scrum/sprint-goal.md (el texto, sin el título).
- scrum/definition-of-done.md: cada línea «- » es un punto de la Definition of Done.
- scrum/product-backlog.md: un ítem por cada «### ID · Título», en el orden del archivo (lo decide el
  Product Owner), con sus campos «- **Campo:** valor», su «**Historia:**» y sus «**Criterios de aceptación**».
- prototipos/: las imágenes y páginas que los ítems enlazan en su campo «Prototipo».

El tablero avisa de los ítems sin prototipo, de los prototipos que ningún ítem enlaza y de los enlaces
a archivos que no existen. No inventa nada: lo que no está en los archivos no aparece.
"""
from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

ESTADOS = ['Propuesto', 'Refinado', 'Listo', 'En Sprint', 'Hecho']
IMAGENES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg'}
PAGINAS = {'.html', '.htm'}
_ITEM = re.compile(r'^###\s+(\S+)\s*·\s*(.+?)\s*$')
_CAMPO = re.compile(r'^-\s+\*\*(.+?):\*\*\s*(.*)$')
_HISTORIA = re.compile(r'^\*\*Historia:\*\*\s*(.*)$')
_CRITERIOS = re.compile(r'^\*\*Criterios de aceptaci[oó]n\*\*\s*$')


@dataclass
class Item:
    id: str
    titulo: str
    campos: dict = field(default_factory=dict)
    historia: str = ''
    criterios: list = field(default_factory=list)

    def campo(self, nombre: str) -> str:
        return self.campos.get(nombre.lower(), '').strip()

    @property
    def prototipos(self) -> list[str]:
        valor = self.campo('Prototipo')
        if not valor or valor.lower().startswith('sin prototipo'):
            return []
        return [p.strip().strip('`') for p in valor.split(',') if p.strip()]


def texto_de(ruta: Path) -> str:
    """El texto de un archivo de Scrum, sin títulos ni comentarios HTML."""
    if not ruta.exists():
        return ''
    t = re.sub(r'<!--.*?-->', '', ruta.read_text(encoding='utf-8'), flags=re.S)
    return '\n'.join(l for l in t.splitlines() if not l.lstrip().startswith('#')).strip()


def leer_dod(ruta: Path) -> list[str]:
    """Los puntos de la Definition of Done: las líneas que empiezan con «- »."""
    return [l.strip()[2:].strip() for l in texto_de(ruta).splitlines() if l.strip().startswith('- ')]


def leer_backlog(texto: str) -> list[Item]:
    texto = re.sub(r'<!--.*?-->', '', texto, flags=re.S)
    items: list[Item] = []
    actual: Item | None = None
    en_criterios = False
    for linea in texto.splitlines():
        m = _ITEM.match(linea)
        if m:
            actual = Item(m.group(1), m.group(2))
            items.append(actual)
            en_criterios = False
            continue
        if actual is None:
            continue
        if linea.startswith('## '):          # otra sección del documento: se termina el ítem
            actual, en_criterios = None, False
            continue
        if _CRITERIOS.match(linea):
            en_criterios = True
            continue
        m = _HISTORIA.match(linea)
        if m:
            actual.historia, en_criterios = m.group(1).strip(), False
            continue
        if en_criterios and linea.lstrip().startswith('- '):
            actual.criterios.append(linea.lstrip()[2:].strip())
            continue
        m = _CAMPO.match(linea)
        if m and not en_criterios:
            actual.campos[m.group(1).strip().lower()] = m.group(2)
    return items


def revisar_prototipos(items: list[Item], raiz: Path) -> dict:
    """Ítems sin prototipo, enlaces rotos y prototipos que ningún ítem usa."""
    usados, rotos = set(), []
    for it in items:
        for p in it.prototipos:
            ruta = (raiz / p).resolve()
            usados.add(ruta)
            if not ruta.exists():
                rotos.append((it.id, p))
    carpeta = raiz / 'prototipos'
    archivos = sorted(f for f in carpeta.rglob('*') if f.is_file() and f.suffix.lower() in IMAGENES | PAGINAS) \
        if carpeta.exists() else []
    return {'sin_prototipo': [it.id for it in items if not it.prototipos], 'rotos': rotos,
            'sin_item': [f.relative_to(raiz).as_posix() for f in archivos if f.resolve() not in usados]}


def _enlace(ruta: str, raiz: Path, salida: Path) -> str:
    return Path(os.path.relpath(raiz / ruta, salida)).as_posix()


def _html_prototipo(p: str, raiz: Path, salida: Path) -> str:
    destino = escape(_enlace(p, raiz, salida))
    if Path(p).suffix.lower() in IMAGENES:
        return f'<a href="{destino}" target="_blank"><img src="{destino}" alt="Prototipo {escape(p)}"></a>'
    return f'<a class="proto" href="{destino}" target="_blank">Abrir prototipo: {escape(p)}</a>'


def _html_item(it: Item, raiz: Path, salida: Path) -> str:
    datos = ''.join(f'<span><b>{escape(k)}:</b> {escape(it.campo(k))}</span>'
                    for k in ('Épica', 'Sprint', 'Estimación') if it.campo(k))
    criterios = ''.join(f'<li>{escape(c)}</li>' for c in it.criterios)
    protos = ''.join(_html_prototipo(p, raiz, salida) for p in it.prototipos) \
        or '<p class="aviso">Sin prototipo</p>'
    extra = ''
    if it.campo('Spec'):
        extra += f'<p><a href="{escape(_enlace(it.campo("Spec").strip("`"), raiz, salida))}" target="_blank">Spec</a></p>'
    if it.campo('Origen'):
        extra += f'<p class="origen">{escape(it.campo("Origen"))}</p>'
    return (f'<article class="item"><h3><span class="id">{escape(it.id)}</span> {escape(it.titulo)}</h3>'
            f'<div class="datos">{datos}</div>'
            + (f'<p class="historia">{escape(it.historia)}</p>' if it.historia else '')
            + (f'<details><summary>Criterios de aceptación ({len(it.criterios)})</summary><ul>{criterios}</ul></details>'
               if it.criterios else '')
            + f'<div class="protos">{protos}</div>{extra}</article>')


def _columnas(items: list[Item]) -> list[tuple[str, list[Item]]]:
    otros = [e for e in dict.fromkeys(it.campo('Estado') or 'Sin estado' for it in items) if e not in ESTADOS]
    return [(e, [it for it in items if (it.campo('Estado') or 'Sin estado') == e]) for e in ESTADOS + otros]


def generar_html(items: list[Item], product_goal: str, sprint_goal: str, raiz: Path, salida: Path,
                 dod: list[str] | None = None) -> str:
    rev = revisar_prototipos(items, raiz)
    avisos = []
    if rev['sin_prototipo']:
        avisos.append(f'Ítems sin prototipo: {escape(", ".join(rev["sin_prototipo"]))}')
    for iid, p in rev['rotos']:
        avisos.append(f'{escape(iid)} enlaza {escape(p)}, que no existe')
    if rev['sin_item']:
        avisos.append(f'Prototipos que ningún ítem enlaza: {escape(", ".join(rev["sin_item"]))}')
    cols = ''.join(f'<section class="col"><h2>{escape(e)} <small>{len(its)}</small></h2>'
                   + ''.join(_html_item(it, raiz, salida) for it in its) + '</section>'
                   for e, its in _columnas(items) if its or e in ESTADOS)
    return f'''<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Product Backlog</title>
<style>
body {{ font-family: Calibri, Arial, sans-serif; margin: 0; background: #F4F8F9; color: #1F2933; }}
header {{ background: #fff; padding: 18px 28px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
h1 {{ margin: 0 0 8px; color: #0F3D4A; }}
.meta p {{ margin: 4px 0; }} .avisos {{ margin: 14px 28px; }}
.avisos p {{ background: #FDF1DD; border-radius: 8px; padding: 8px 12px; margin: 6px 0; }}
.tablero {{ display: flex; gap: 14px; padding: 14px 28px; overflow-x: auto; align-items: flex-start; }}
.col {{ flex: 0 0 300px; }} .col h2 {{ font-size: 17px; color: #0F3D4A; }} small {{ color: #5B6770; }}
.item {{ background: #fff; border-radius: 10px; padding: 12px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
.item h3 {{ font-size: 15px; margin: 0 0 6px; }} .id {{ color: #1B6E7E; }}
.datos span {{ display: inline-block; font-size: 12px; background: #E8F3F4; border-radius: 6px; padding: 2px 6px; margin: 0 4px 4px 0; }}
.historia {{ font-size: 14px; }} .origen {{ font-size: 12px; color: #5B6770; font-style: italic; }}
.protos img {{ width: 100%; border: 1px solid #D5E2E4; border-radius: 6px; margin-top: 6px; }}
.proto {{ display: block; margin-top: 6px; }} .aviso {{ color: #9A5B00; font-size: 13px; }}
details {{ font-size: 13px; }}
</style></head><body>
<header><h1>Product Backlog</h1><div class="meta">
<p><b>Product Goal:</b> {escape(product_goal) or 'sin definir (scrum/product-goal.md)'}</p>
<p><b>Sprint Goal:</b> {escape(sprint_goal) or 'sin definir (scrum/sprint-goal.md)'}</p>
<details><summary><b>Definition of Done</b> ({len(dod or [])} puntos, vale para todos los ítems)</summary>
<ul>{''.join(f'<li>{escape(d)}</li>' for d in dod or []) or '<li>sin definir (scrum/definition-of-done.md)</li>'}</ul></details>
<p>{len(items)} ítems en el orden del Product Owner.</p></div></header>
<div class="avisos">{''.join(f'<p>{a}</p>' for a in avisos)}</div>
<main class="tablero">{cols}</main>
</body></html>
'''


def construir(raiz: Path, salida: Path) -> Path:
    backlog = raiz / 'scrum' / 'product-backlog.md'
    if not backlog.exists():
        raise SystemExit(f'No existe {backlog}. Genera el backlog con /generar-backlog.')
    items = leer_backlog(backlog.read_text(encoding='utf-8'))
    salida.mkdir(parents=True, exist_ok=True)
    pagina = salida / 'index.html'
    pagina.write_text(generar_html(items, texto_de(raiz / 'scrum' / 'product-goal.md'),
                                   texto_de(raiz / 'scrum' / 'sprint-goal.md'), raiz, salida,
                                   leer_dod(raiz / 'scrum' / 'definition-of-done.md')), encoding='utf-8')
    return pagina


def main() -> None:
    a = argparse.ArgumentParser(description='Genera el tablero web del Product Backlog.')
    a.add_argument('--raiz', type=Path, default=Path('.'), help='Carpeta del proyecto (la que tiene scrum/)')
    a.add_argument('--salida', type=Path, default=None, help='Carpeta del tablero (por omisión, <raiz>/tablero)')
    args = a.parse_args()
    raiz = args.raiz.resolve()
    print(f'Tablero: {construir(raiz, (args.salida or raiz / "tablero").resolve())}')


if __name__ == '__main__':
    main()
