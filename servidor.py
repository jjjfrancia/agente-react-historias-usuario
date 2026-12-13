"""Página web del agente: corre el agente y muestra en vivo el proceso, el pensamiento y los resultados.

    py -3.14 servidor.py          ->  http://localhost:8620

Necesita AGENTE_MODELO y la clave del proveedor en el entorno (ver README).
"""
from __future__ import annotations

import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import azure_devops
import llm
import prompts
from agente import Corrida, correr
from tools.backlog import Estado, a_dict, guardar
from tools.lectura import Entrevista

AQUI = Path(__file__).resolve().parent
WEB = AQUI / 'web'
PDF = AQUI / 'datos' / 'entrevista_pos.pdf'
SALIDAS = AQUI / 'salidas'
PUERTO = int(os.getenv('AGENTE_PUERTO', '8620'))
MAX_PASOS = int(os.getenv('AGENTE_MAX_PASOS', '90'))

# Qué etapa es cada llamada interna al modelo (Tree of Thoughts y Self-Refine no pasan por el bucle ReAct)
ETAPAS = {prompts.PRODUCT_GOAL: 'Product Goal: proponer', prompts.TOT_RAMAS: 'Tree of Thoughts: proponer 3 ramas',
          prompts.TOT_EVALUAR: 'Tree of Thoughts: evaluar rama', prompts.TOT_EXPANDIR: 'Tree of Thoughts: expandir rama a PBIs',
          prompts.SPRINT_GOAL: 'Sprint Goal: proponer', prompts.REFINAR: 'Self-Refine: borrador',
          prompts.CRITICAR: 'Self-Refine: crítica', prompts.MEJORAR: 'Self-Refine: mejora',
          prompts.DIVIDIR: 'Dividir historia'}

# Tools después de los cuales el backlog cambió y, en modo «inicio», se graba en Azure DevOps
CAMBIAN_BACKLOG = {'generar_backlog_tot', 'definir_sprint_goal', 'refinar_historia', 'validar_invest',
                   'dividir_historia'}
MODOS_AZURE = ('inicio', 'final')


class Sesion:
    """Una corrida a la vez; la página la consulta mientras avanza."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.corriendo = False
        self.eventos: list[dict] = []
        self.estado: Estado | None = None
        self.error = ''
        self.resultado: dict | None = None
        self.modo = 'inicio'
        self.azure: azure_devops.Sincronizador | None = None

    def evento(self, e: dict) -> None:
        with self.lock:
            self.eventos.append(dict(e, t=round(time.time(), 1)))

    def llm_json(self, system: str, usuario: str) -> dict:
        etapa = ETAPAS.get(system, 'Modelo')
        self.evento({'tipo': 'submodelo', 'etapa': etapa})
        r = llm.llamar_json(system, usuario)
        self.evento({'tipo': 'submodelo_respuesta', 'etapa': etapa, 'respuesta': r})
        return r

    def observar(self, e: dict) -> None:
        """Registra el evento y, en modo «inicio», graba en Azure cuando un tool cambió el backlog."""
        self.evento(e)
        if self.azure and e.get('tipo') == 'observacion' and e.get('tool') in CAMBIAN_BACKLOG:
            self.sincronizar()

    def sincronizar(self) -> None:
        try:
            cambios = self.azure.sincronizar(json.loads(json.dumps(a_dict(self.estado), ensure_ascii=False)))
        except (azure_devops.ErrorAzure, OSError) as ex:    # un fallo de Azure no detiene al agente
            return self.evento({'tipo': 'azure_error', 'texto': str(ex)})
        if cambios:
            self.evento({'tipo': 'azure', 'cambios': cambios})

    def iniciar(self, modo: str = 'inicio') -> str:
        if modo not in MODOS_AZURE:
            return f'Modo de grabación desconocido: {modo}'
        with self.lock:
            if self.corriendo:
                return 'Ya hay una corrida en curso.'
            try:
                llm.modelo()
                azure = azure_devops.Sincronizador() if modo == 'inicio' else None
            except llm.SinModelo as e:
                return str(e)
            except (azure_devops.ErrorAzure, OSError) as e:
                return f'No se puede grabar en Azure DevOps desde el inicio: {e}'
            self.corriendo, self.eventos, self.error, self.resultado = True, [], '', None
            self.modo, self.azure = modo, azure
            self.estado = Estado(entrevista=Entrevista.desde_pdf(PDF))
        llm.GASTO = llm.Gasto()
        threading.Thread(target=self._correr, daemon=True).start()
        return ''

    def _correr(self) -> None:
        try:
            c = Corrida(self.estado, llm.completar, self.llm_json, observador=self.observar)
            self.resultado = correr(c, MAX_PASOS, SALIDAS / 'traza_react.jsonl')
            guardar(self.estado, SALIDAS)
            if self.azure:
                self.sincronizar()
        except Exception as e:                       # el error se muestra en la página, entero
            self.error = f'{type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}'
            self.evento({'tipo': 'error', 'texto': self.error})
        finally:
            self.corriendo = False

    def foto(self, desde: int) -> dict:
        with self.lock:
            eventos = self.eventos[desde:]
        estado = None
        for _ in range(5):                    # el agente modifica el estado en otro hilo: se reintenta
            try:
                estado = json.loads(json.dumps(a_dict(self.estado), ensure_ascii=False)) if self.estado else None
                break
            except RuntimeError:
                time.sleep(0.05)
        return {'corriendo': self.corriendo, 'desde': desde, 'eventos': eventos, 'total_eventos': desde + len(eventos),
                'estado': estado, 'error': self.error, 'resultado': self.resultado,
                'modelo': os.getenv('AGENTE_MODELO', ''), 'gasto': str(llm.GASTO), 'modo': self.modo,
                'azure': self.azure.resumen() if self.azure else None}


def ultima_corrida() -> dict:
    """Si no hay corrida en esta sesión, la página muestra la última guardada en salidas/."""
    eventos = []
    traza = SALIDAS / 'traza_react.jsonl'
    if traza.exists():
        for linea in traza.read_text(encoding='utf-8').splitlines():
            x = json.loads(linea)
            if 'respuesta_final' in x:
                eventos.append({'tipo': 'final', 'paso': x['paso'], 'texto': x['respuesta_final']})
                continue
            if x.get('pensamiento'):
                eventos.append({'tipo': 'pensamiento', 'paso': x['paso'], 'texto': x['pensamiento']})
            eventos.append({'tipo': 'accion', 'paso': x['paso'], 'tool': x['tool'], 'argumentos': x['argumentos']})
            eventos.append({'tipo': 'observacion', 'paso': x['paso'], 'tool': x['tool'], 'observacion': x['observacion']})
    bj = SALIDAS / 'backlog.json'
    estado = json.loads(bj.read_text(encoding='utf-8')) if bj.exists() else None
    return {'corriendo': False, 'desde': 0, 'eventos': eventos, 'total_eventos': len(eventos), 'estado': estado,
            'error': '', 'resultado': None, 'modelo': os.getenv('AGENTE_MODELO', ''), 'gasto': '', 'guardada': True}


SESION = Sesion()
TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8'}


class Manejador(BaseHTTPRequestHandler):
    def _enviar(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, datos: dict, codigo: int = 200) -> None:
        self._enviar(codigo, json.dumps(datos, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path == '/api/estado':
            desde = int(parse_qs(url.query).get('desde', ['0'])[0])
            nueva = SESION.corriendo or SESION.estado is not None
            return self._json(SESION.foto(desde) if nueva else ultima_corrida())
        archivo = WEB / ('index.html' if url.path in ('/', '') else url.path.lstrip('/'))
        if archivo.resolve().parent != WEB.resolve() or not archivo.is_file():
            return self._enviar(404, b'No existe', 'text/plain')
        self._enviar(200, archivo.read_bytes(), TIPOS.get(archivo.suffix, 'application/octet-stream'))

    def do_POST(self) -> None:
        ruta = urlparse(self.path).path
        if ruta == '/api/correr':
            largo = int(self.headers.get('Content-Length') or 0)
            cuerpo = json.loads(self.rfile.read(largo) or b'{}') if largo else {}
            problema = SESION.iniciar(cuerpo.get('azure', 'inicio'))
            return self._json({'iniciada': not problema, 'motivo': problema}, 409 if problema else 200)
        if ruta == '/api/azure':
            return self._grabar_azure()
        self._enviar(404, b'No existe', 'text/plain')

    def _grabar_azure(self) -> None:
        """Graba en Azure DevOps el backlog de la corrida terminada (o el último guardado en salidas/)."""
        if SESION.corriendo:
            return self._json({'ok': False, 'motivo': 'Espera a que termine la corrida.'}, 409)
        foto = SESION.foto(0) if SESION.estado is not None else ultima_corrida()
        try:
            return self._json({'ok': True, **azure_devops.grabar(foto['estado'])})
        except azure_devops.ErrorAzure as e:
            return self._json({'ok': False, 'motivo': str(e)}, 400)

    def log_message(self, *_) -> None:
        return


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', PUERTO), Manejador) as s:
        print(f'Agente ReAct: http://localhost:{PUERTO}/  (Ctrl+C para detener)')
        s.serve_forever()
