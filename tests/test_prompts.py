import prompts

SECCIONES = ['CONTEXTO:', 'ROL:', 'ACCIÓN:', 'FORMATO:', 'TARGET:']
TODOS = ['AGENTE', 'PRODUCT_GOAL', 'TOT_RAMAS', 'TOT_EVALUAR', 'TOT_EXPANDIR', 'SPRINT_GOAL',
         'REFINAR', 'CRITICAR', 'MEJORAR', 'DIVIDIR']


def test_todos_los_prompts_tienen_craft_en_orden():
    for nombre in TODOS:
        texto = getattr(prompts, nombre)
        posiciones = [texto.find(s) for s in SECCIONES]
        assert -1 not in posiciones, nombre
        assert posiciones == sorted(posiciones), nombre


def test_los_prompts_no_traen_valores_de_la_entrevista():
    """Ningún prompt trae escritas necesidades del caso: salen del PDF."""
    vetadas = ['yape', 'plin', 'fiado', 'arqueo', 'código de barras', 'kevin', 'lucía', 'sunat']
    for nombre in TODOS:
        texto = getattr(prompts, nombre).lower()
        assert not [v for v in vetadas if v in texto], nombre


def test_tecnicas_declaradas_en_su_prompt():
    assert 'Tree of Thoughts' in prompts.TOT_RAMAS and 'Tree of Thoughts' in prompts.TOT_EXPANDIR
    for nombre in ('REFINAR', 'CRITICAR', 'MEJORAR'):
        assert 'Self-Refine' in getattr(prompts, nombre)
    assert 'ReAct' in prompts.AGENTE
