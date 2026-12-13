"""Catálogo de tools que ve el modelo (esquemas JSON) y el despachador que las ejecuta.

El modelo solo PIDE un tool por su nombre y argumentos. Quien lo ejecuta es ejecutar(), aquí.
"""
from __future__ import annotations

from typing import Callable

from tools import refinamiento, tot
from tools.backlog import Estado, registrar_necesidad


def _tool(nombre: str, descripcion: str, props: dict | None = None, requeridos: list | None = None) -> dict:
    return {'type': 'function', 'function': {
        'name': nombre, 'description': descripcion,
        'parameters': {'type': 'object', 'properties': props or {}, 'required': requeridos or []}}}


_ID = {'type': 'string', 'description': 'Id del PBI, por ejemplo P01'}

TOOLS = [
    _tool('leer_pagina', 'Devuelve el texto de una página de la entrevista (PDF).',
          {'n': {'type': 'integer', 'description': 'Número de página, desde 1'}}, ['n']),
    _tool('buscar_en_entrevista', 'Busca un patrón (regex, sin distinguir mayúsculas) y devuelve '
          'fragmentos literales con su página.', {'patron': {'type': 'string'}}, ['patron']),
    _tool('registrar_necesidad', 'Registra una necesidad de la usuaria. Se rechaza si la cita no '
          'está literal en esa página.',
          {'texto': {'type': 'string', 'description': 'La necesidad en una frase'},
           'cita': {'type': 'string', 'description': 'Texto literal copiado de la entrevista'},
           'pagina': {'type': 'integer'}}, ['texto', 'cita', 'pagina']),
    _tool('definir_product_goal', 'Propone el Product Goal desde las necesidades registradas.'),
    _tool('generar_backlog_tot', 'Construye el Product Backlog hacia el Product Goal con Tree of '
          'Thoughts: 3 ramas, evaluación, poda, expansión de 2 y elección de 1.'),
    _tool('definir_sprint_goal', 'Propone el Sprint Goal del primer Sprint con los PBIs indicados.',
          {'items': {'type': 'array', 'items': {'type': 'string'}, 'description': 'Ids de PBIs'}},
          ['items']),
    _tool('refinar_historia', 'Refina un PBI como historia con criterios Dado/Cuando/Entonces y su cita.',
          {'pbi_id': _ID}, ['pbi_id']),
    _tool('validar_invest', 'Revisa la historia refinada con reglas INVEST fijas.', {'pbi_id': _ID}, ['pbi_id']),
    _tool('dividir_historia', 'Divide en 2 o 3 una historia que validar_invest marcó como grande.',
          {'pbi_id': _ID}, ['pbi_id']),
]


def ejecutar(estado: Estado, nombre: str, args: dict, llm: Callable, aprobador: Callable) -> dict:
    """Ejecuta el tool pedido. Un error vuelve al modelo como observación, no corta el agente."""
    e = estado.entrevista
    acciones = {
        'leer_pagina': lambda: e.leer_pagina(int(args['n'])),
        'buscar_en_entrevista': lambda: e.buscar(args['patron']),
        'registrar_necesidad': lambda: registrar_necesidad(estado, args['texto'], args['cita'],
                                                           int(args['pagina'])),
        'definir_product_goal': lambda: refinamiento.definir_product_goal(estado, llm, aprobador),
        'generar_backlog_tot': lambda: tot.generar_backlog_tot(estado, llm),
        'definir_sprint_goal': lambda: refinamiento.definir_sprint_goal(estado, llm, args.get('items', [])),
        'refinar_historia': lambda: refinamiento.refinar_historia(estado, llm, args['pbi_id']),
        'validar_invest': lambda: refinamiento.validar_invest(estado, args['pbi_id']),
        'dividir_historia': lambda: refinamiento.dividir_historia(estado, llm, args['pbi_id']),
    }
    if nombre not in acciones:
        return {'error': f'No existe el tool {nombre}.'}
    try:
        return acciones[nombre]()
    except KeyError as falta:
        return {'error': f'Falta el argumento {falta} para {nombre}.'}
    except (ValueError, TypeError) as err:
        return {'error': f'{type(err).__name__}: {err}'}
