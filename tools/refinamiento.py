"""Product Goal, Sprint Goal y refinamiento. El modelo redacta; el código verifica.

- definir_product_goal: el modelo propone; el aprobador lo acepta (por omisión, sin consultar).
- definir_sprint_goal: solo con Product Goal aprobado y backlog; los PBIs deben existir.
- refinar_historia: Self-Refine (borrador, crítica, mejora); la cita tiene que estar literal en el PDF.
- validar_invest: reglas fijas, cero tokens.
- dividir_historia: parte una historia que no pasó INVEST.
"""
from __future__ import annotations

import json
import re
from typing import Callable

import prompts
from tools.backlog import Estado

Llm = Callable[[str, str], dict]
Aprobador = Callable[[dict], tuple[bool, str]]

MIN_CRITERIOS, MAX_CRITERIOS = 3, 7
MAX_RONDAS_REFINE = 2
_VAGAS = re.compile(r'\b(r[aá]pid[oa]s?|f[aá]cil(es)?|amigable|intuitiv[oa]|adecuad[oa]|mejor)\b', re.I)


def _necesidades_txt(estado: Estado, ids: list[str] | None = None) -> str:
    sel = [n for n in estado.necesidades if ids is None or n.id in ids]
    return '\n'.join(f'{n.id}: {n.texto} (pág. {n.pagina}: «{n.cita}»)' for n in sel)


def definir_product_goal(estado: Estado, llm: Llm, aprobador: Aprobador) -> dict:
    if not estado.necesidades:
        return {'error': 'Registra primero las necesidades con su cita.'}
    prop = llm(prompts.PRODUCT_GOAL, _necesidades_txt(estado))
    conocidos = {n.id for n in estado.necesidades}
    inventados = [i for i in prop.get('sostenido_por', []) if i not in conocidos]
    if inventados or not prop.get('sostenido_por'):
        return {'error': f'El Product Goal propuesto cita necesidades que no existen: {inventados}. '
                         'Vuelve a llamar a definir_product_goal.'}
    aprobado, texto = aprobador(prop)
    if not aprobado:
        return {'aprobado': False, 'propuesta': prop.get('texto'),
                'motivo': 'El Product Goal no fue aprobado. No sigas hasta tener uno aprobado.'}
    estado.product_goal = {'texto': texto, 'propuesto': prop.get('texto'), 'razon': prop.get('razon', ''),
                           'sostenido_por': prop['sostenido_por'], 'aprobado': True}
    return {'aprobado': True, 'product_goal': texto, 'corregido': texto != prop.get('texto')}


def definir_sprint_goal(estado: Estado, llm: Llm, items: list[str]) -> dict:
    if not (estado.product_goal and estado.backlog):
        return {'error': 'Hacen falta el Product Goal aprobado y el backlog del Tree of Thoughts.'}
    pbis = [p for p in estado.backlog if p['id'] in items] or estado.backlog[:5]
    ids = sorted({i for p in pbis for i in p.get('necesidades', [])})
    ctx = (f'Product Goal: {estado.product_goal["texto"]}\n\nPBIs en orden:\n'
           + '\n'.join(f'{p["id"]} [{p.get("epica", "")}]: {p.get("titulo")} (necesidades {p["necesidades"]})'
                       for p in pbis)
           + f'\n\nLo que dijo la usuaria sobre esas necesidades:\n{_necesidades_txt(estado, ids)}')
    sg = llm(prompts.SPRINT_GOAL, ctx)
    elegidos = [i for i in sg.get('pbis', []) if estado.pbi(i)]
    if not sg.get('texto') or not elegidos:
        return {'error': 'El Sprint Goal llegó sin texto o sin PBIs del backlog. Vuelve a llamar.'}
    estado.sprint_goal = {'texto': sg['texto'], 'pbis': elegidos,
                          'aporte_al_product_goal': sg.get('aporte_al_product_goal', '')}
    return estado.sprint_goal


def _cita_valida(estado: Estado, h: dict) -> bool:
    try:
        return estado.entrevista.cita_existe(h.get('cita', ''), int(h.get('pagina', 0)))
    except (TypeError, ValueError):
        return False


def _self_refine(llm: Llm, ctx: str, h: dict, estado: Estado) -> tuple[dict, list[dict]]:
    """Self-Refine: critica (reglas INVEST + modelo) y mejora, hasta que nada quede por corregir."""
    rondas: list[dict] = []
    for n in range(1, MAX_RONDAS_REFINE + 1):
        fallas = evaluar_invest(h)['fallas']
        if not _cita_valida(estado, h):
            fallas.append('la cita no está literal en el PDF')
        crit = llm(prompts.CRITICAR, f'{ctx}\n\nHistoria:\n{json.dumps(h, ensure_ascii=False)}\n\n'
                                     f'Fallas de las reglas INVEST: {fallas or "ninguna"}')
        obs = list(crit.get('observaciones', [])) + fallas
        rondas.append({'ronda': n, 'aprobada_por_critica': bool(crit.get('aprobada')), 'observaciones': obs})
        if crit.get('aprobada') and not fallas:
            break
        h = llm(prompts.MEJORAR, f'{ctx}\n\nHistoria:\n{json.dumps(h, ensure_ascii=False)}\n\n'
                                 f'Observaciones a atender:\n' + '\n'.join(f'- {o}' for o in obs))
    return h, rondas


def refinar_historia(estado: Estado, llm: Llm, pbi_id: str) -> dict:
    pbi = estado.pbi(pbi_id)
    if not pbi:
        return {'error': f'No existe el PBI {pbi_id}.'}
    ctx = (f'PBI {pbi_id}: {pbi.get("titulo")}\n\nNecesidades y citas:\n'
           f'{_necesidades_txt(estado, pbi.get("necesidades", []))}')
    h, rondas = _self_refine(llm, ctx, llm(prompts.REFINAR, ctx), estado)
    if not _cita_valida(estado, h):
        return {'error': 'Tras el Self-Refine la cita no está literal en el PDF. Vuelve a refinar.',
                'rondas': rondas}
    h['self_refine'] = rondas
    estado.historias[pbi_id] = h
    return {'pbi': pbi_id, 'historia': h}


def evaluar_invest(h: dict) -> dict:
    """Reglas fijas de INVEST que se pueden comprobar sin modelo."""
    fallas = [f'falta «{c}»' for c in ('como', 'quiero', 'para') if not str(h.get(c, '')).strip()]
    criterios = h.get('criterios', [])
    if len(criterios) < MIN_CRITERIOS:
        fallas.append(f'tiene {len(criterios)} criterios; mínimo {MIN_CRITERIOS} (Testable)')
    for i, c in enumerate(criterios, 1):
        if not all(str(c.get(k, '')).strip() for k in ('dado', 'cuando', 'entonces')):
            fallas.append(f'criterio {i} incompleto (Testable)')
        elif _VAGAS.search(c['entonces']) and not re.search(r'\d', c['entonces']):
            fallas.append(f'criterio {i} no es verificable: «{c["entonces"]}» (Testable)')
    mezcla = ' y ' in f' {h.get("quiero", "")} '
    grande = len(criterios) > MAX_CRITERIOS or mezcla
    if mezcla:
        fallas.append('«quiero» une dos funciones con «y» (Small)')
    if len(criterios) > MAX_CRITERIOS:
        fallas.append(f'{len(criterios)} criterios; más de {MAX_CRITERIOS} indica historia grande (Small)')
    return {'cumple': not fallas, 'fallas': fallas, 'grande': grande}


def validar_invest(estado: Estado, pbi_id: str) -> dict:
    h = estado.historias.get(pbi_id)
    if not h:
        return {'error': f'{pbi_id} no está refinado todavía.'}
    h['invest'] = evaluar_invest(h)
    return {'pbi': pbi_id, **h['invest']}


def dividir_historia(estado: Estado, llm: Llm, pbi_id: str) -> dict:
    h = estado.historias.get(pbi_id)
    if not h:
        return {'error': f'{pbi_id} no está refinado todavía.'}
    partes = llm(prompts.DIVIDIR, json.dumps(h, ensure_ascii=False)).get('historias', [])
    partes = [p for p in partes if _cita_valida(estado, p)]
    if len(partes) < 2:
        return {'error': 'La división no dio al menos 2 historias con cita válida.'}
    pos = next(i for i, p in enumerate(estado.backlog) if p['id'] == pbi_id)
    original = estado.backlog.pop(pos)
    nuevos = []
    for k, parte in enumerate(partes, 1):
        nid = f'{pbi_id}.{k}'
        estado.backlog.insert(pos + k - 1, dict(original, id=nid, titulo=parte.get('titulo')))
        estado.historias[nid] = parte
        nuevos.append(nid)
    del estado.historias[pbi_id]
    if estado.sprint_goal and pbi_id in estado.sprint_goal['pbis']:
        i = estado.sprint_goal['pbis'].index(pbi_id)
        estado.sprint_goal['pbis'][i:i + 1] = nuevos
    return {'dividido': pbi_id, 'nuevos': nuevos, 'siguiente': 'valida cada una con validar_invest'}
