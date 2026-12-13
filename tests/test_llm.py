from types import SimpleNamespace

import pytest

import llm


def _guion(monkeypatch, respuestas):
    cola, vistos = list(respuestas), []

    def completar(mensajes, tools=None):
        vistos.append(list(mensajes))
        return SimpleNamespace(content=cola.pop(0))
    monkeypatch.setattr(llm, 'completar', completar)
    return vistos


def test_json_roto_se_devuelve_al_modelo_y_se_corrige(monkeypatch):
    vistos = _guion(monkeypatch, ['{"a": 1 "b": 2}', '{"a": 1, "b": 2}'])
    assert llm.llamar_json('s', 'u') == {'a': 1, 'b': 2}
    assert "Expecting ',' delimiter" in vistos[1][-1]['content']
    assert vistos[1][-2] == {'role': 'assistant', 'content': '{"a": 1 "b": 2}'}


def test_json_roto_siempre_falla_tras_las_correcciones(monkeypatch):
    _guion(monkeypatch, ['{mal'] * (llm.REPARACIONES_JSON + 1))
    with pytest.raises(ValueError, match='JSON inválido tras'):
        llm.llamar_json('s', 'u')


def test_json_envuelto_en_markdown():
    assert llm.parse_json('```json\n{"x": 1}\n```') == {'x': 1}
