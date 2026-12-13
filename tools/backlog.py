"""Estado del agente y tools deterministas: registrar necesidades y guardar el resultado."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from tools.lectura import Entrevista


@dataclass
class Necesidad:
    id: str
    texto: str
    cita: str
    pagina: int


@dataclass
class Estado:
    entrevista: Entrevista
    necesidades: list[Necesidad] = field(default_factory=list)
    product_goal: dict | None = None          # {'texto', 'sostenido_por', 'aprobado'}
    arbol_tot: dict | None = None             # ramas, puntajes y descartes
    backlog: list[dict] = field(default_factory=list)
    sprint_goal: dict | None = None
    historias: dict[str, dict] = field(default_factory=dict)   # id de PBI -> historia refinada

    def necesidad(self, nid: str) -> Necesidad | None:
        return next((n for n in self.necesidades if n.id == nid), None)

    def pbi(self, pid: str) -> dict | None:
        return next((p for p in self.backlog if p.get('id') == pid), None)


def registrar_necesidad(estado: Estado, texto: str, cita: str, pagina: int) -> dict:
    """Guarda la necesidad solo si la cita está, literal, en esa página."""
    if not texto.strip():
        return {'registrada': False, 'motivo': 'La necesidad está vacía.'}
    if not estado.entrevista.cita_existe(cita, pagina):
        return {'registrada': False,
                'motivo': f'La cita no aparece literal en la página {pagina}. Búscala con '
                          'buscar_en_entrevista y cópiala tal cual.'}
    repetida = next((n for n in estado.necesidades
                     if n.cita.strip().lower() == cita.strip().lower()), None)
    if repetida:
        return {'registrada': False, 'motivo': f'Esa cita ya sostiene a {repetida.id}.'}
    n = Necesidad(id=f'N{len(estado.necesidades) + 1:02d}', texto=texto.strip(),
                  cita=cita.strip(), pagina=pagina)
    estado.necesidades.append(n)
    return {'registrada': True, 'id': n.id, 'total_necesidades': len(estado.necesidades)}


def a_dict(estado: Estado) -> dict:
    return {
        'necesidades': [asdict(n) for n in estado.necesidades],
        'product_goal': estado.product_goal,
        'arbol_tot': estado.arbol_tot,
        'backlog': estado.backlog,
        'sprint_goal': estado.sprint_goal,
        'historias_refinadas': estado.historias,
    }


def _md_historia(pid: str, h: dict) -> list[str]:
    lineas = [f'### {pid}: {h.get("titulo", "")}',
              f'Como {h.get("como")} quiero {h.get("quiero")} para {h.get("para")}.', '',
              'Criterios de aceptación:']
    for c in h.get('criterios', []):
        lineas.append(f'- Dado {c.get("dado")}, cuando {c.get("cuando")}, entonces {c.get("entonces")}.')
    lineas.append(f'\nOrigen (página {h.get("pagina")}): «{h.get("cita")}»')
    inv = h.get('invest') or {}
    lineas.append(f'INVEST: {"cumple" if inv.get("cumple") else "no cumple"}'
                  + (f' ({"; ".join(inv.get("fallas", []))})' if inv.get('fallas') else ''))
    return lineas + ['']


def a_markdown(estado: Estado) -> str:
    pg = estado.product_goal or {}
    sg = estado.sprint_goal or {}
    lineas = ['# Product Backlog: punto de venta y cierre de caja', '',
              f'**Product Goal:** {pg.get("texto", "(sin definir)")}', '',
              f'**Sprint Goal del primer Sprint:** {sg.get("texto", "(sin definir)")}', '',
              '## Necesidades con cita', '']
    lineas += [f'- {n.id} (pág. {n.pagina}): {n.texto}. «{n.cita}»' for n in estado.necesidades]
    lineas += ['', '## Product Backlog ordenado', '']
    for i, p in enumerate(estado.backlog, 1):
        lineas.append(f'{i}. {p.get("id")} [{p.get("epica", "")}] {p.get("titulo")} '
                      f'(necesidades: {", ".join(p.get("necesidades", []))})')
    lineas += ['', '## Elementos refinados', '']
    for pid, h in estado.historias.items():
        lineas += _md_historia(pid, h)
    return '\n'.join(lineas)


def guardar(estado: Estado, carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    rj, rm = carpeta / 'backlog.json', carpeta / 'backlog.md'
    rj.write_text(json.dumps(a_dict(estado), ensure_ascii=False, indent=2), encoding='utf-8')
    rm.write_text(a_markdown(estado), encoding='utf-8')
    return [rj, rm]
