import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kit-backlog"))

from pathlib import Path

import tablero_backlog as tb

BACKLOG = """# Product Backlog

<!-- comentario que no es un ítem
### XX-99 · Falso
-->

## Ítems

### PB-01 · Cerrar caja
- **Épica:** Caja
- **Estado:** Refinado
- **Sprint:** 1
- **Prototipo:** prototipos/cierre.png
- **Spec:** specs/pb-01.md
- **Origen:** «Cerrar la caja y saber si cuadra» (entrevista, pág. 4)

**Historia:** Como dueña, quiero ver la diferencia del turno, para saber cuánto falta.

**Criterios de aceptación**
- Dado un turno abierto, cuando lo cierro, entonces veo la diferencia.
- Dado un faltante, cuando cierro, entonces se pide el motivo.

### PB-02 · Cobrar <script>
- **Épica:** Venta
- **Estado:** Propuesto
- **Prototipo:** sin prototipo

### PB-03 · Arqueo
- **Estado:** Revisar con la dueña
- **Prototipo:** prototipos/no_existe.html, prototipos/arqueo.html

## Notas
- **Esto:** no es un campo de ningún ítem
"""


def _proyecto(tmp_path: Path) -> Path:
    (tmp_path / 'scrum').mkdir()
    (tmp_path / 'scrum' / 'product-backlog.md').write_text(BACKLOG, encoding='utf-8')
    (tmp_path / 'scrum' / 'product-goal.md').write_text('# Product Goal\n\nCerrar la caja en diez minutos.\n',
                                                         encoding='utf-8')
    (tmp_path / 'scrum' / 'definition-of-done.md').write_text(
        '# Definition of Done\n\n<!-- - comentario -->\n- Pasan las pruebas.\n- Revisado por otra persona.\n',
        encoding='utf-8')
    (tmp_path / 'prototipos').mkdir()
    for f in ('cierre.png', 'arqueo.html', 'suelto.png'):
        (tmp_path / 'prototipos' / f).write_bytes(b'x')
    return tmp_path


def test_lee_items_en_orden_con_campos_historia_y_criterios():
    items = tb.leer_backlog(BACKLOG)
    assert [i.id for i in items] == ['PB-01', 'PB-02', 'PB-03']
    p = items[0]
    assert p.campo('Épica') == 'Caja' and p.campo('estado') == 'Refinado' and p.campo('Sprint') == '1'
    assert p.historia.startswith('Como dueña')
    assert len(p.criterios) == 2 and p.criterios[1].startswith('Dado un faltante')


def test_los_comentarios_y_otras_secciones_no_son_items():
    items = tb.leer_backlog(BACKLOG)
    assert 'XX-99' not in [i.id for i in items]
    assert items[2].campo('Esto') == ''


def test_prototipos_de_un_item():
    items = tb.leer_backlog(BACKLOG)
    assert items[0].prototipos == ['prototipos/cierre.png']
    assert items[1].prototipos == []
    assert items[2].prototipos == ['prototipos/no_existe.html', 'prototipos/arqueo.html']


def test_revisa_sin_prototipo_enlaces_rotos_y_prototipos_sin_item(tmp_path):
    raiz = _proyecto(tmp_path)
    rev = tb.revisar_prototipos(tb.leer_backlog(BACKLOG), raiz)
    assert rev['sin_prototipo'] == ['PB-02']
    assert rev['rotos'] == [('PB-03', 'prototipos/no_existe.html')]
    assert rev['sin_item'] == ['prototipos/suelto.png']


def test_tablero_muestra_imagen_enlace_avisos_y_escapa_html(tmp_path):
    raiz = _proyecto(tmp_path)
    html = tb.construir(raiz, raiz / 'tablero').read_text(encoding='utf-8')
    assert '<img src="../prototipos/cierre.png"' in html
    assert 'href="../prototipos/arqueo.html"' in html
    assert 'Cerrar la caja en diez minutos.' in html
    assert 'Ítems sin prototipo: PB-02' in html and 'prototipos/suelto.png' in html
    assert 'no_existe.html, que no existe' in html
    assert '<script>' not in html and '&lt;script&gt;' in html


def test_estados_en_columnas_y_estado_desconocido_al_final(tmp_path):
    raiz = _proyecto(tmp_path)
    html = tb.construir(raiz, raiz / 'tablero').read_text(encoding='utf-8')
    orden = [html.index(f'<h2>{e} ') for e in ('Propuesto', 'Refinado', 'Listo', 'En Sprint', 'Hecho',
                                              'Revisar con la dueña')]
    assert orden == sorted(orden)


def test_sin_backlog_se_detiene(tmp_path):
    try:
        tb.construir(tmp_path, tmp_path / 'tablero')
    except SystemExit as e:
        assert '/generar-backlog' in str(e)
    else:
        raise AssertionError('debía detenerse')


def test_lee_la_definition_of_done_sin_titulo_ni_comentarios(tmp_path):
    raiz = _proyecto(tmp_path)
    assert tb.leer_dod(raiz / 'scrum' / 'definition-of-done.md') == ['Pasan las pruebas.', 'Revisado por otra persona.']


def test_tablero_muestra_la_dod_o_avisa_que_falta(tmp_path):
    raiz = _proyecto(tmp_path)
    html = tb.construir(raiz, raiz / 'tablero').read_text(encoding='utf-8')
    assert '<li>Pasan las pruebas.</li>' in html and '(2 puntos' in html
    (raiz / 'scrum' / 'definition-of-done.md').unlink()
    html = tb.construir(raiz, raiz / 'tablero').read_text(encoding='utf-8')
    assert 'sin definir (scrum/definition-of-done.md)' in html
