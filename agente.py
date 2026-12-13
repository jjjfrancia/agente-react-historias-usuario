"""Agente ReAct: de la entrevista al Product Goal, el Product Backlog, el Sprint Goal y 3 historias refinadas.

    py -3.14 servidor.py      la página web que corre el agente y muestra todo el proceso
    py -3.14 agente.py        la misma corrida en consola

Este archivo es la APLICACIÓN CLIENTE: manda al modelo el pedido y la lista de tools, ejecuta el tool
que el modelo pide, le devuelve el resultado y repite hasta la respuesta final o el tope de pasos.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import llm
import prompts
from tools.backlog import Estado, guardar
from tools.catalogo import TOOLS, ejecutar
from tools.lectura import Entrevista

AQUI = Path(__file__).resolve().parent
MAX_OBS = 4000          # caracteres de cada observación que vuelven al modelo


def aprobar_sin_consultar(propuesta: dict) -> tuple[bool, str]:
    """El Product Goal propuesto se acepta tal cual: la corrida no se detiene a preguntar."""
    return True, propuesta.get('texto', '')


def _consola(evento: dict) -> None:
    t = evento['tipo']
    if t == 'pensamiento':
        print(f'\n[{evento["paso"]}] Pensamiento: {evento["texto"]}')
    elif t == 'accion':
        print(f'[{evento["paso"]}] Acción: {evento["tool"]}({json.dumps(evento["argumentos"], ensure_ascii=False)[:160]})')
    elif t == 'observacion':
        print(f'[{evento["paso"]}] Observación: {json.dumps(evento["observacion"], ensure_ascii=False)[:300]}')
    elif t == 'final':
        print(f'\n{evento["texto"]}')


@dataclass
class Corrida:
    """Lo que necesita el bucle: el estado, el modelo, el aprobador y a quién avisar de cada evento."""
    estado: Estado
    completar: Callable
    llm_json: Callable
    aprobador: Callable = aprobar_sin_consultar
    observador: Callable = _consola


def pensamiento(msg) -> str:
    """El razonamiento del paso: unos modelos lo dan en content; Nemotron, en reasoning_content."""
    return (msg.content or getattr(msg, 'reasoning_content', None) or '').strip()


def _como_dict(msg) -> dict:
    d = {'role': 'assistant', 'content': msg.content or ''}
    if getattr(msg, 'tool_calls', None):
        d['tool_calls'] = [{'id': tc.id, 'type': 'function',
                            'function': {'name': tc.function.name, 'arguments': tc.function.arguments}}
                           for tc in msg.tool_calls]
    return d


def _paso(c: Corrida, msg, mensajes: list, traza, n: int) -> bool:
    """Ejecuta los tools que pidió el modelo. Devuelve False si no pidió ninguno (respuesta final)."""
    mensajes.append(_como_dict(msg))
    idea = pensamiento(msg)
    if idea and getattr(msg, 'tool_calls', None):       # sin tools, el texto es la respuesta final
        c.observador({'tipo': 'pensamiento', 'paso': n, 'texto': idea})
    for tc in getattr(msg, 'tool_calls', None) or []:
        nombre = tc.function.name
        try:
            args = json.loads(tc.function.arguments or '{}')
        except json.JSONDecodeError:
            args = {}
            obs = {'error': 'Los argumentos no son JSON válido.'}
        else:
            c.observador({'tipo': 'accion', 'paso': n, 'tool': nombre, 'argumentos': args})
            obs = ejecutar(c.estado, nombre, args, c.llm_json, c.aprobador)
        c.observador({'tipo': 'observacion', 'paso': n, 'tool': nombre, 'observacion': obs})
        mensajes.append({'role': 'tool', 'tool_call_id': tc.id, 'name': nombre,
                         'content': json.dumps(obs, ensure_ascii=False)[:MAX_OBS]})
        traza.write(json.dumps({'paso': n, 'pensamiento': idea, 'tool': nombre,
                                'argumentos': args, 'observacion': obs}, ensure_ascii=False) + '\n')
        traza.flush()                                   # la traza se puede leer mientras corre
    return bool(getattr(msg, 'tool_calls', None))


def correr(c: Corrida, max_pasos: int, ruta_traza: Path) -> dict:
    """El bucle ReAct: pensar, actuar (tool), observar, repetir."""
    mensajes = [{'role': 'system', 'content': prompts.AGENTE},
                {'role': 'user', 'content': f'La entrevista tiene {c.estado.entrevista.total} páginas. '
                                            'Construye el backlog siguiendo tu orden de trabajo.'}]
    ruta_traza.parent.mkdir(parents=True, exist_ok=True)
    with ruta_traza.open('w', encoding='utf-8') as traza:
        for n in range(1, max_pasos + 1):
            msg = c.completar(mensajes, TOOLS)
            if not _paso(c, msg, mensajes, traza, n):
                final = msg.content or pensamiento(msg)
                traza.write(json.dumps({'paso': n, 'respuesta_final': final}, ensure_ascii=False) + '\n')
                c.observador({'tipo': 'final', 'paso': n, 'texto': final})
                return {'terminado': True, 'pasos': n, 'respuesta_final': final}
    texto = f'Se alcanzó el tope de {max_pasos} pasos sin respuesta final.'
    c.observador({'tipo': 'final', 'paso': max_pasos, 'texto': texto})
    return {'terminado': False, 'pasos': max_pasos, 'respuesta_final': texto}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--pdf', type=Path, default=AQUI / 'datos' / 'entrevista_pos.pdf')
    ap.add_argument('--salidas', type=Path, default=AQUI / 'salidas')
    ap.add_argument('--max-pasos', type=int, default=90)
    a = ap.parse_args()
    try:
        print(f'Modelo: {llm.modelo()}')
    except llm.SinModelo as e:
        print(e)
        return 2
    if not a.pdf.exists():
        print(f'No está el PDF {a.pdf}. Genéralo con: py -3.14 generar_pdf.py')
        return 2
    estado = Estado(entrevista=Entrevista.desde_pdf(a.pdf))
    res = correr(Corrida(estado, llm.completar, llm.llamar_json), a.max_pasos, a.salidas / 'traza_react.jsonl')
    archivos = guardar(estado, a.salidas)
    print(f'\nPasos: {res["pasos"]} · Gasto: {llm.GASTO}')
    print('Archivos: ' + ', '.join(str(p) for p in archivos + [a.salidas / 'traza_react.jsonl']))
    return 0 if res['terminado'] else 1


if __name__ == '__main__':
    sys.exit(main())
