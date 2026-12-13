import json
from types import SimpleNamespace

from agente import Corrida, correr


def _llamada(nombre, args, i):
    return SimpleNamespace(id=f'c{i}', function=SimpleNamespace(name=nombre, arguments=json.dumps(args)))


def _modelo_guionado(turnos, razonamiento=False):
    """Doble del modelo: cada turno es (pensamiento, [(tool, args)]) o (respuesta_final, [])."""
    cola = list(turnos)
    vistos = []

    def completar(mensajes, tools):
        vistos.append(list(mensajes))
        texto, llamadas = cola.pop(0)
        return SimpleNamespace(content=None if razonamiento else texto,
                               reasoning_content=texto if razonamiento else None,
                               tool_calls=[_llamada(n, a, i) for i, (n, a) in enumerate(llamadas)] or None)
    return completar, vistos


def _corrida(estado, completar, eventos):
    return Corrida(estado, completar, None, observador=eventos.append)


def test_bucle_ejecuta_tools_devuelve_observacion_y_termina(estado, tmp_path):
    completar, vistos = _modelo_guionado([
        ('Leo la página 1.', [('leer_pagina', {'n': 1})]),
        ('Registro la necesidad.', [('registrar_necesidad', {'texto': 'Rapidez', 'cita': 'Que sea rápido.',
                                                              'pagina': 1})]),
        ('Listo.', []),
    ])
    traza = tmp_path / 'traza.jsonl'
    r = correr(_corrida(estado, completar, []), 10, traza)
    assert r == {'terminado': True, 'pasos': 3, 'respuesta_final': 'Listo.'}
    assert [n.id for n in estado.necesidades] == ['N01']
    obs = [m for m in vistos[1] if m['role'] == 'tool']
    assert 'Que sea rápido' in obs[0]['content']                 # el modelo recibió lo que leyó el código
    lineas = [json.loads(x) for x in traza.read_text(encoding='utf-8').splitlines()]
    assert [x.get('tool') for x in lineas[:2]] == ['leer_pagina', 'registrar_necesidad']
    assert lineas[-1]['respuesta_final'] == 'Listo.'


def test_eventos_en_orden_pensamiento_accion_observacion(estado, tmp_path):
    completar, _ = _modelo_guionado([('Leo.', [('leer_pagina', {'n': 1})]), ('Fin.', [])])
    eventos = []
    correr(_corrida(estado, completar, eventos), 5, tmp_path / 't.jsonl')
    assert [e['tipo'] for e in eventos] == ['pensamiento', 'accion', 'observacion', 'final']


def test_pensamiento_en_reasoning_content_se_captura(estado, tmp_path):
    completar, _ = _modelo_guionado([('Pienso leer la página 1.', [('leer_pagina', {'n': 1})]),
                                     ('Fin.', [])], razonamiento=True)
    eventos = []
    traza = tmp_path / 't.jsonl'
    correr(_corrida(estado, completar, eventos), 5, traza)
    assert eventos[0] == {'tipo': 'pensamiento', 'paso': 1, 'texto': 'Pienso leer la página 1.'}
    assert json.loads(traza.read_text(encoding='utf-8').splitlines()[0])['pensamiento'] == 'Pienso leer la página 1.'


def test_tool_desconocido_vuelve_como_error_y_sigue(estado, tmp_path):
    completar, vistos = _modelo_guionado([('x', [('borrar_todo', {})]), ('fin', [])])
    r = correr(_corrida(estado, completar, []), 5, tmp_path / 't.jsonl')
    assert r['terminado'] and 'No existe el tool' in vistos[1][-1]['content']


def test_tope_de_pasos(estado, tmp_path):
    completar, _ = _modelo_guionado([('otra vez', [('leer_pagina', {'n': 1})])] * 3)
    r = correr(_corrida(estado, completar, []), 3, tmp_path / 't.jsonl')
    assert r['terminado'] is False and r['pasos'] == 3


def test_argumento_faltante_no_rompe_el_agente(estado, tmp_path):
    completar, vistos = _modelo_guionado([('x', [('leer_pagina', {})]), ('fin', [])])
    correr(_corrida(estado, completar, []), 5, tmp_path / 't.jsonl')
    assert 'Falta el argumento' in vistos[1][-1]['content']
