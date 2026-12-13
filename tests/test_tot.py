from conftest import LlmGuionado

from tools.backlog import Necesidad
from tools.tot import cobertura, generar_backlog_tot


def _con_necesidades(estado, n=4):
    estado.necesidades = [Necesidad(f'N0{i}', f'nec {i}', f'cita {i}', 1) for i in range(1, n + 1)]
    estado.product_goal = {'texto': 'PG', 'aprobado': True}
    return estado


def _rama(nombre, ids):
    return {'nombre': nombre, 'criterio': 'c', 'epicas': [{'nombre': 'E', 'necesidades': ids}]}


def _ev(aporte, indep):
    return {'aporte': aporte, 'independencia': indep, 'razon_aporte': 'r', 'razon_independencia': 'r'}


def test_sin_product_goal_aprobado_no_hay_tot(estado):
    _con_necesidades(estado)
    estado.product_goal = {'texto': 'PG', 'aprobado': False}
    assert 'error' in generar_backlog_tot(estado, LlmGuionado([]))


def test_cobertura_la_cuenta_el_codigo(estado):
    _con_necesidades(estado)
    assert cobertura(estado, [{'necesidades': ['N01', 'N02', 'N99']}]) == 0.5


def test_poda_la_peor_expande_dos_y_elige_una(estado):
    _con_necesidades(estado)
    llm = LlmGuionado([
        {'ramas': [_rama('A', ['N01', 'N02', 'N03', 'N04']), _rama('B', ['N01', 'N02']),
                   _rama('C', ['N01', 'N77'])]},
        _ev(5, 5), _ev(3, 3), _ev(1, 1),                                   # nivel 1
        {'pbis': [{'titulo': 'a1', 'epica': 'E', 'necesidades': ['N01', 'N02', 'N03', 'N04']}]},
        _ev(5, 4),                                                         # expansión de A
        {'pbis': [{'titulo': 'b1', 'epica': 'E', 'necesidades': ['N01']}]},
        _ev(5, 5),                                                         # expansión de B
    ])
    r = generar_backlog_tot(estado, llm)
    assert r['rama_elegida'] == 'A'                       # gana por cobertura, que no decide el modelo
    assert estado.arbol_tot['podadas_nivel1'] == ['C']
    assert estado.arbol_tot['nivel1'][2]['ids_inventados'] == ['N77']
    assert [p['id'] for p in estado.backlog] == ['P01']
    assert 'motivo_descarte' in estado.arbol_tot['nivel2'][1]


def test_puntaje_fuera_de_rango_se_acota(estado):
    _con_necesidades(estado, 1)
    llm = LlmGuionado([{'ramas': [_rama('A', ['N01']), _rama('B', ['N01'])]},
                       _ev(99, -3), _ev(1, 1),
                       {'pbis': [{'titulo': 'x', 'necesidades': ['N01']}]}, _ev(1, 1),
                       {'pbis': [{'titulo': 'y', 'necesidades': ['N01']}]}, _ev(1, 1)])
    generar_backlog_tot(estado, llm)
    ev = estado.arbol_tot['nivel1'][0]['evaluacion']
    assert (ev['aporte'], ev['independencia']) == (5, 1)
