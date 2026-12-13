"""Tree of Thoughts para el Product Backlog.

Nivel 1: el modelo propone 3 ramas (formas de organizar el backlog en épicas). Cada rama se evalúa:
la COBERTURA la cuenta el código; el APORTE al Product Goal y la INDEPENDENCIA las juzga el modelo.
Se poda la peor. Nivel 2: las 2 que quedan se expanden a PBIs, se vuelven a evaluar y se elige 1.
El árbol completo, con descartes y motivos, queda en estado.arbol_tot.
"""
from __future__ import annotations

import json
from typing import Callable

import prompts
from tools.backlog import Estado

Llm = Callable[[str, str], dict]

PESO_COBERTURA, PESO_APORTE, PESO_INDEPENDENCIA = 0.4, 0.3, 0.3


def _contexto(estado: Estado) -> str:
    nec = '\n'.join(f'{n.id}: {n.texto} (cita pág. {n.pagina}: «{n.cita}»)' for n in estado.necesidades)
    return f'Product Goal: {estado.product_goal["texto"]}\n\nNecesidades:\n{nec}'


def _ids_validos(estado: Estado, ids: list) -> tuple[list[str], list[str]]:
    conocidos = {n.id for n in estado.necesidades}
    validos = [i for i in ids if i in conocidos]
    return validos, [i for i in ids if i not in conocidos]


def cobertura(estado: Estado, grupos: list[dict]) -> float:
    """Fracción de necesidades registradas que aparecen en algún grupo (épica o PBI)."""
    if not estado.necesidades:
        return 0.0
    cubiertas = {i for g in grupos for i in g.get('necesidades', [])} & {n.id for n in estado.necesidades}
    return round(len(cubiertas) / len(estado.necesidades), 3)


def _limpiar(estado: Estado, grupos: list[dict]) -> list[str]:
    """Quita ids que el modelo inventó y devuelve cuáles eran."""
    inventados: list[str] = []
    for g in grupos:
        g['necesidades'], malos = _ids_validos(estado, g.get('necesidades', []))
        inventados += malos
    return inventados


def _evaluar(estado: Estado, llm: Llm, rama: dict, grupos: list[dict]) -> dict:
    ev = llm(prompts.TOT_EVALUAR, f'{_contexto(estado)}\n\nRama:\n{json.dumps(rama, ensure_ascii=False)}')
    cob = cobertura(estado, grupos)
    aporte = max(1, min(5, int(ev.get('aporte', 1))))
    indep = max(1, min(5, int(ev.get('independencia', 1))))
    puntaje = round(PESO_COBERTURA * cob + PESO_APORTE * aporte / 5 + PESO_INDEPENDENCIA * indep / 5, 3)
    return {'cobertura': cob, 'aporte': aporte, 'razon_aporte': ev.get('razon_aporte', ''),
            'independencia': indep, 'razon_independencia': ev.get('razon_independencia', ''),
            'puntaje': puntaje}


def _nivel1(estado: Estado, llm: Llm) -> list[dict]:
    ramas = llm(prompts.TOT_RAMAS, _contexto(estado)).get('ramas', [])[:3]
    for r in ramas:
        r['ids_inventados'] = _limpiar(estado, r.get('epicas', []))
        r['evaluacion'] = _evaluar(estado, llm, r, r.get('epicas', []))
    return sorted(ramas, key=lambda r: r['evaluacion']['puntaje'], reverse=True)


def _nivel2(estado: Estado, llm: Llm, rama: dict) -> dict:
    pbis = llm(prompts.TOT_EXPANDIR,
               f'{_contexto(estado)}\n\nRama:\n{json.dumps(rama, ensure_ascii=False)}').get('pbis', [])
    inventados = _limpiar(estado, pbis)
    ev = _evaluar(estado, llm, {'nombre': rama['nombre'], 'pbis': pbis}, pbis)
    return {'rama': rama['nombre'], 'pbis': pbis, 'ids_inventados': inventados, 'evaluacion': ev}


def generar_backlog_tot(estado: Estado, llm: Llm) -> dict:
    if not (estado.product_goal and estado.product_goal.get('aprobado')):
        return {'error': 'Primero el Product Goal: llama a definir_product_goal.'}
    if not estado.necesidades:
        return {'error': 'No hay necesidades registradas.'}
    ramas = _nivel1(estado, llm)
    if len(ramas) < 2:
        return {'error': f'El modelo propuso {len(ramas)} rama(s); hacen falta al menos 2 para comparar.'}
    podadas = ramas[2:]
    for r in podadas:
        r['motivo_descarte'] = f'Puntaje {r["evaluacion"]["puntaje"]}, el más bajo del nivel 1.'
    expandidas = sorted((_nivel2(estado, llm, r) for r in ramas[:2]),
                        key=lambda e: e['evaluacion']['puntaje'], reverse=True)
    elegida, perdedora = expandidas[0], expandidas[1]
    perdedora['motivo_descarte'] = (f'Puntaje {perdedora["evaluacion"]["puntaje"]} contra '
                                    f'{elegida["evaluacion"]["puntaje"]} de «{elegida["rama"]}».')
    estado.backlog = [dict(p, id=f'P{i:02d}') for i, p in enumerate(elegida['pbis'], 1)]
    estado.arbol_tot = {'nivel1': ramas, 'podadas_nivel1': [r['nombre'] for r in podadas],
                        'nivel2': expandidas, 'elegida': elegida['rama']}
    return {'rama_elegida': elegida['rama'], 'puntaje': elegida['evaluacion']['puntaje'],
            'descartadas': [r['nombre'] for r in podadas] + [perdedora['rama']],
            'backlog': [{'id': p['id'], 'titulo': p.get('titulo'), 'necesidades': p['necesidades']}
                        for p in estado.backlog]}
