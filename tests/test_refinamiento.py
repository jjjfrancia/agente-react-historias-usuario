from conftest import LlmGuionado

from tools.backlog import Necesidad
from tools.refinamiento import (definir_product_goal, definir_sprint_goal, dividir_historia,
                                evaluar_invest, refinar_historia, validar_invest)

CITA = 'Que sea rápido. Eso es lo principal.'


def _historia(**cambios):
    h = {'titulo': 't', 'como': 'cajera', 'quiero': 'cobrar con código de barras', 'para': 'atender la cola',
         'criterios': [{'dado': 'd', 'cuando': 'c', 'entonces': f'e{i}'} for i in range(3)],
         'cita': CITA, 'pagina': 1}
    h.update(cambios)
    return h


def _con_backlog(estado):
    estado.necesidades = [Necesidad('N01', 'Rapidez', CITA, 1)]
    estado.product_goal = {'texto': 'PG', 'aprobado': True}
    estado.backlog = [{'id': 'P01', 'titulo': 'cobro', 'necesidades': ['N01']},
                      {'id': 'P02', 'titulo': 'cierre', 'necesidades': ['N01']}]
    return estado


def test_product_goal_con_necesidad_inventada_se_rechaza(estado):
    estado.necesidades = [Necesidad('N01', 'x', CITA, 1)]
    r = definir_product_goal(estado, LlmGuionado([{'texto': 'PG', 'sostenido_por': ['N09']}]),
                             lambda p: (True, p['texto']))
    assert 'error' in r and estado.product_goal is None


def test_product_goal_rechazado_por_el_po_no_se_guarda(estado):
    estado.necesidades = [Necesidad('N01', 'x', CITA, 1)]
    r = definir_product_goal(estado, LlmGuionado([{'texto': 'PG', 'sostenido_por': ['N01']}]),
                             lambda p: (False, ''))
    assert r['aprobado'] is False and estado.product_goal is None


def test_product_goal_corregido_por_el_po_guarda_su_texto(estado):
    estado.necesidades = [Necesidad('N01', 'x', CITA, 1)]
    r = definir_product_goal(estado, LlmGuionado([{'texto': 'PG modelo', 'sostenido_por': ['N01']}]),
                             lambda p: (True, 'PG del PO'))
    assert r['corregido'] and estado.product_goal['texto'] == 'PG del PO'


def test_sprint_goal_descarta_pbis_que_no_existen(estado):
    _con_backlog(estado)
    r = definir_sprint_goal(estado, LlmGuionado([{'texto': 'SG', 'pbis': ['P01', 'P99']}]), ['P01'])
    assert r['pbis'] == ['P01']


def test_sprint_goal_recibe_las_citas_de_la_usuaria(estado):
    _con_backlog(estado)
    llm = LlmGuionado([{'texto': 'SG', 'pbis': ['P01']}])
    definir_sprint_goal(estado, llm, ['P01'])
    usuario = llm.recibido[0][1]
    assert 'Product Goal: PG' in usuario and CITA in usuario and 'pág. 1' in usuario


def test_refinar_con_cita_inventada_no_se_guarda(estado):
    _con_backlog(estado)
    mala = _historia(cita='Quiero contabilidad')
    llm = LlmGuionado([mala, {'aprobada': True}, mala, {'aprobada': True}, mala])
    r = refinar_historia(estado, llm, 'P01')
    assert 'error' in r and 'P01' not in estado.historias
    assert all('la cita no está literal en el PDF' in x['observaciones'] for x in r['rondas'])


def test_self_refine_para_si_la_critica_aprueba_y_invest_cumple(estado):
    _con_backlog(estado)
    llm = LlmGuionado([_historia(), {'aprobada': True, 'observaciones': []}])
    refinar_historia(estado, llm, 'P01')
    assert len(llm.recibido) == 2                        # borrador + una crítica, sin mejora
    assert estado.historias['P01']['self_refine'][0]['aprobada_por_critica'] is True


def test_self_refine_mejora_lo_que_invest_rechaza_aunque_el_modelo_apruebe(estado):
    _con_backlog(estado)
    floja = _historia(criterios=[{'dado': 'd', 'cuando': 'c', 'entonces': 'es rápido'}])
    llm = LlmGuionado([floja, {'aprobada': True}, _historia(titulo='mejorada'), {'aprobada': True}])
    refinar_historia(estado, llm, 'P01')
    h = estado.historias['P01']
    assert h['titulo'] == 'mejorada' and len(h['self_refine']) == 2
    mejora_pedida = llm.recibido[2][1]
    assert 'mínimo 3' in mejora_pedida and 'no es verificable' in mejora_pedida


def test_self_refine_respeta_el_tope_de_rondas(estado):
    _con_backlog(estado)
    llm = LlmGuionado([_historia(), {'aprobada': False, 'observaciones': ['x']}, _historia(),
                       {'aprobada': False, 'observaciones': ['y']}, _historia()])
    refinar_historia(estado, llm, 'P01')
    assert len(estado.historias['P01']['self_refine']) == 2 and not llm.respuestas


def test_invest_historia_correcta_cumple():
    assert evaluar_invest(_historia()) == {'cumple': True, 'fallas': [], 'grande': False}


def test_invest_pocos_criterios_y_criterio_vago():
    h = _historia(criterios=[{'dado': 'd', 'cuando': 'c', 'entonces': 'el cobro es rápido'}])
    fallas = evaluar_invest(h)['fallas']
    assert any('mínimo 3' in f for f in fallas) and any('no es verificable' in f for f in fallas)


def test_invest_vago_con_numero_si_es_verificable():
    crit = [{'dado': 'd', 'cuando': 'c', 'entonces': 'el cobro es rápido: menos de 5 segundos'}] * 3
    assert evaluar_invest(_historia(criterios=crit))['cumple']


def test_invest_quiero_con_y_es_grande():
    r = evaluar_invest(_historia(quiero='cobrar y cerrar la caja'))
    assert r['grande'] and not r['cumple']


def test_dividir_reemplaza_el_pbi_y_actualiza_el_sprint(estado):
    _con_backlog(estado)
    estado.historias['P01'] = _historia(quiero='cobrar y cerrar')
    estado.sprint_goal = {'texto': 'SG', 'pbis': ['P01', 'P02']}
    validar_invest(estado, 'P01')
    r = dividir_historia(estado, LlmGuionado([{'historias': [_historia(titulo='a'), _historia(titulo='b')]}]), 'P01')
    assert r['nuevos'] == ['P01.1', 'P01.2']
    assert [p['id'] for p in estado.backlog] == ['P01.1', 'P01.2', 'P02']
    assert estado.sprint_goal['pbis'] == ['P01.1', 'P01.2', 'P02']
    assert 'P01' not in estado.historias
