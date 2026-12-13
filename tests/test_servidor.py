import servidor


class SincFalso:
    def __init__(self, falla=None):
        self.llamadas, self.falla = 0, falla

    def sincronizar(self, estado):
        self.llamadas += 1
        if self.falla:
            raise self.falla
        return [{'tipo': 'Epic', 'titulo': 'X', 'id': 1, 'url': 'u', 'hecho': 'creado'}]


def _sesion(estado, sinc):
    s = servidor.Sesion()
    s.estado, s.azure = estado, sinc
    return s


def test_graba_solo_despues_de_tools_que_cambian_el_backlog(estado):
    sinc = SincFalso()
    s = _sesion(estado, sinc)
    s.observar({'tipo': 'observacion', 'tool': 'leer_pagina', 'observacion': {}})
    s.observar({'tipo': 'accion', 'tool': 'refinar_historia', 'argumentos': {}})
    assert sinc.llamadas == 0
    s.observar({'tipo': 'observacion', 'tool': 'refinar_historia', 'observacion': {}})
    assert sinc.llamadas == 1
    assert s.eventos[-1]['tipo'] == 'azure' and s.eventos[-1]['cambios'][0]['hecho'] == 'creado'


def test_modo_final_no_graba_mientras_genera(estado):
    s = _sesion(estado, None)
    s.observar({'tipo': 'observacion', 'tool': 'generar_backlog_tot', 'observacion': {}})
    assert [e['tipo'] for e in s.eventos] == ['observacion']


def test_un_fallo_de_azure_se_muestra_y_no_detiene_al_agente(estado):
    s = _sesion(estado, SincFalso(servidor.azure_devops.ErrorAzure('401')))
    s.observar({'tipo': 'observacion', 'tool': 'definir_sprint_goal', 'observacion': {}})
    assert s.eventos[-1] == {**s.eventos[-1], 'tipo': 'azure_error', 'texto': '401'}


def test_modo_desconocido_no_inicia():
    assert 'desconocido' in servidor.Sesion().iniciar('otro')
