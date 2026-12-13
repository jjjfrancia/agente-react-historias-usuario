from pathlib import Path

from tools.backlog import a_markdown, registrar_necesidad
from tools.lectura import Entrevista, normalizar

PDF = Path(__file__).resolve().parent.parent / 'datos' / 'entrevista_pos.pdf'


def test_cita_literal_con_salto_de_linea_distinto(estado):
    assert estado.entrevista.cita_existe('Que sea rápido. Eso es   lo principal.', 1)


def test_cita_en_otra_pagina_no_vale(estado):
    assert not estado.entrevista.cita_existe('Que sea rápido.', 2)


def test_cita_inventada_no_vale(estado):
    assert not estado.entrevista.cita_existe('Quiero un módulo de contabilidad', 1)


def test_leer_pagina_fuera_de_rango(estado):
    assert 'error' in estado.entrevista.leer_pagina(3)


def test_buscar_devuelve_pagina_y_fragmento(estado):
    r = estado.entrevista.buscar('código de barras')
    assert r['hallazgos'][0]['pagina'] == 1
    assert 'código de barras' in r['hallazgos'][0]['fragmento']


def test_buscar_patron_invalido(estado):
    assert 'error' in estado.entrevista.buscar('(')


def test_registrar_rechaza_cita_que_no_esta(estado):
    r = registrar_necesidad(estado, 'Contabilidad', 'Quiero contabilidad', 1)
    assert r['registrada'] is False and not estado.necesidades


def test_registrar_acepta_cita_literal_y_numera(estado):
    r = registrar_necesidad(estado, 'Cobrar con código de barras',
                            'Quiero que pasen el código de barras y salga el precio solo.', 1)
    assert r == {'registrada': True, 'id': 'N01', 'total_necesidades': 1}


def test_registrar_rechaza_la_misma_cita_dos_veces(estado):
    cita = 'Que sea rápido.'
    registrar_necesidad(estado, 'Rapidez', cita, 1)
    assert registrar_necesidad(estado, 'Otra', cita, 1)['registrada'] is False


def test_markdown_lleva_la_cita(estado):
    registrar_necesidad(estado, 'Rapidez', 'Que sea rápido.', 1)
    assert '«Que sea rápido.»' in a_markdown(estado)


def test_normalizar_unifica_comillas_y_espacios():
    assert normalizar('«Hola»\n  Mundo') == '"hola" mundo'


def test_el_pdf_real_tiene_las_frases_de_la_entrevista():
    e = Entrevista.desde_pdf(PDF)
    assert e.total >= 4
    assert any(e.cita_existe('Que sea rápido. Eso es lo principal, que sea rápido.', n)
               for n in range(1, e.total + 1))
    assert not any('Página' in p.splitlines()[-1] for p in e.paginas if p)
