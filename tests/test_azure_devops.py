import pytest

import azure_devops as az

ESTADO = {
    'necesidades': [{'id': 'N01', 'texto': 'Cuadrar caja', 'cita': 'Cerrar la caja y saber si cuadra.', 'pagina': 4},
                    {'id': 'N02', 'texto': 'Cobro', 'cita': 'pasen el código', 'pagina': 1}],
    'product_goal': {'texto': 'PG de prueba'},
    'sprint_goal': {'texto': 'SG de prueba', 'pbis': ['P01']},
    'backlog': [{'id': 'P01', 'titulo': 'Cierre', 'epica': 'Caja', 'necesidades': ['N01']},
                {'id': 'P02', 'titulo': 'Cobro', 'epica': 'Venta', 'necesidades': ['N02']},
                {'id': 'P03', 'titulo': 'Arqueo', 'epica': 'Caja', 'necesidades': ['N01']}],
    'historias_refinadas': {'P01': {'titulo': 'Cerrar caja', 'como': 'dueña', 'quiero': 'ver la diferencia',
                                    'para': 'saber si falta', 'criterios': [{'dado': 'd', 'cuando': 'c', 'entonces': 'e'}],
                                    'invest': {'cumple': True, 'fallas': []}}},
}


def test_una_epica_por_epica_en_orden_con_sus_pbis():
    p = az.plan(ESTADO)
    assert [e['titulo'] for e in p] == ['Caja', 'Venta']
    assert [h['titulo'] for h in p[0]['hijos']] == ['P01 · Cerrar caja', 'P03 · Arqueo']
    assert 'PG de prueba' in p[0]['descripcion']


def test_pbi_del_sprint_lleva_etiqueta_sprint_goal_y_criterios():
    h = az.plan(ESTADO)[0]['hijos'][0]
    assert 'Sprint 1' in h['etiquetas'] and 'refinada' in h['etiquetas']
    assert 'SG de prueba' in h['descripcion'] and 'Cerrar la caja y saber si cuadra.' in h['descripcion']
    assert 'Dado d, cuando c, entonces e' in h['criterios'] and 'INVEST: cumple' in h['criterios']


def test_pbi_fuera_del_sprint_sin_etiqueta_ni_criterios():
    h = az.plan(ESTADO)[1]['hijos'][0]
    assert 'Sprint 1' not in h['etiquetas'] and h['criterios'] == ''


def test_sin_backlog_no_graba():
    with pytest.raises(az.ErrorAzure):
        az.plan({'backlog': []})


def test_faltan_credenciales(monkeypatch, tmp_path):
    monkeypatch.setattr(az, 'SECRETOS', tmp_path / 'no_existe.env')
    for k in ('AZDO_ORG', 'AZDO_PROJECT', 'AZDO_PAT'):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(az.ErrorAzure, match='AZDO_PAT'):
        az.credenciales()


def test_texto_con_html_se_escapa():
    est = dict(ESTADO, product_goal={'texto': '<script>x</script>'})
    assert '<script>' not in az.plan(est)[0]['descripcion']


class AzureFalso:
    """Doble de Azure DevOps: registra lo que se crea y lo que se actualiza."""

    def __init__(self, monkeypatch, ya=None):
        self.creados, self.actualizados, self.n = [], [], 100
        monkeypatch.setattr(az, 'credenciales', lambda: ('org', 'proy', 'pat'))
        monkeypatch.setattr(az, 'tipo_de_hijo', lambda *a: 'Product Backlog Item')
        monkeypatch.setattr(az, 'existentes', lambda *a: dict(ya or {}))
        monkeypatch.setattr(az, '_crear', self.crear)
        monkeypatch.setattr(az, '_actualizar', lambda org, pat, wid, item: self.actualizados.append((wid, item['titulo'])))

    def crear(self, org, proyecto, pat, tipo, item, padre=None):
        self.n += 1
        self.creados.append((tipo, item['titulo'], padre))
        return self.n


def _sin_refinar():
    return dict(ESTADO, historias_refinadas={}, sprint_goal=None)


def test_sincronizar_crea_epicas_y_pbis_con_su_padre(monkeypatch):
    f = AzureFalso(monkeypatch)
    cambios = az.Sincronizador().sincronizar(_sin_refinar())
    assert [c[1] for c in f.creados] == ['Caja', 'P01 · Cierre', 'P03 · Arqueo', 'Venta', 'P02 · Cobro']
    assert f.creados[1][2] == 101 and f.creados[4][2] == 104
    assert len(cambios) == 5 and all(c['hecho'] == 'creado' for c in cambios)


def test_sin_cambios_no_vuelve_a_grabar(monkeypatch):
    f = AzureFalso(monkeypatch)
    s = az.Sincronizador()
    s.sincronizar(_sin_refinar())
    assert s.sincronizar(_sin_refinar()) == [] and f.actualizados == []


def test_al_refinar_actualiza_el_mismo_pbi_sin_duplicarlo(monkeypatch):
    f = AzureFalso(monkeypatch)
    s = az.Sincronizador()
    s.sincronizar(_sin_refinar())
    cambios = s.sincronizar(ESTADO)
    assert len(f.creados) == 5
    assert (102, 'P01 · Cerrar caja') in f.actualizados
    assert {c['hecho'] for c in cambios} == {'actualizado'}


def test_pbi_dividido_queda_marcado_y_los_nuevos_se_crean(monkeypatch):
    f = AzureFalso(monkeypatch)
    s = az.Sincronizador()
    s.sincronizar(_sin_refinar())
    dividido = dict(_sin_refinar(), backlog=[
        {'id': 'P01', 'titulo': 'Cierre', 'epica': 'Caja', 'necesidades': ['N01']},
        {'id': 'P02', 'titulo': 'Cobro', 'epica': 'Venta', 'necesidades': ['N02']},
        {'id': 'P03.1', 'titulo': 'Arqueo A', 'epica': 'Caja', 'necesidades': ['N01']},
        {'id': 'P03.2', 'titulo': 'Arqueo B', 'epica': 'Caja', 'necesidades': ['N01']}])
    s.sincronizar(dividido)
    assert ('Product Backlog Item', 'P03.1 · Arqueo A', 101) in f.creados
    assert f.actualizados == [(103, 'P03 · Arqueo')]
    assert 'dividida' in s.ultimo[103][2]['value']


def test_reusa_lo_que_ya_existe_en_el_proyecto(monkeypatch):
    f = AzureFalso(monkeypatch, ya={'Caja': 7})
    az.Sincronizador().sincronizar(_sin_refinar())
    assert 'Caja' not in [c[1] for c in f.creados]
    assert ('Product Backlog Item', 'P01 · Cierre', 7) in f.creados
    assert f.actualizados == []          # lo que ya existía no se modifica
