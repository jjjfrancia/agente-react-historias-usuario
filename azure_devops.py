"""Graba el resultado del agente en Azure DevOps: una Épica por épica del backlog y un hijo por PBI.

- El Product Goal va en la descripción de cada Épica; el Sprint Goal, en la de cada PBI del Sprint,
  que además lleva la etiqueta «Sprint 1».
- Las historias refinadas llevan «Como… quiero… para…» en la descripción y los criterios
  Dado / Cuando / Entonces en el campo de criterios de aceptación, con la cita de la entrevista.
- No duplica: si un título ya existe en el proyecto, lo salta y lo dice.
- No toca IterationPath ni estimaciones.

Credenciales, nunca en el código: entorno o el archivo .env de esta carpeta (AZDO_ORG, AZDO_PROJECT, AZDO_PAT).
El PAT necesita alcance Work Items (lectura y escritura).
"""
from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

API = '7.0'
SECRETOS = Path(__file__).resolve().parent / '.env'
ETIQUETA = 'agente-react'


class ErrorAzure(RuntimeError):
    pass


def credenciales() -> tuple[str, str, str]:
    datos = {}
    if SECRETOS.exists():
        for linea in SECRETOS.read_text(encoding='utf-8').splitlines():
            if '=' in linea and not linea.lstrip().startswith('#'):
                k, v = linea.split('=', 1)
                datos[k.strip()] = v.strip().strip('"')
    org = os.getenv('AZDO_ORG') or datos.get('AZDO_ORG', '')
    proyecto = os.getenv('AZDO_PROJECT') or datos.get('AZDO_PROJECT', '')
    pat = os.getenv('AZDO_PAT') or datos.get('AZDO_PAT', '')
    faltan = [n for n, v in (('AZDO_ORG', org), ('AZDO_PROJECT', proyecto), ('AZDO_PAT', pat)) if not v]
    if faltan:
        raise ErrorAzure(f'Faltan {", ".join(faltan)} en {SECRETOS} o en el entorno.')
    return org, proyecto, pat


def _pedir(url: str, pat: str, cuerpo=None, tipo: str = 'application/json', metodo: str = '') -> dict:
    cab = {'Authorization': 'Basic ' + base64.b64encode(f':{pat}'.encode()).decode(), 'Accept': 'application/json'}
    datos = None
    if cuerpo is not None:
        datos = json.dumps(cuerpo).encode()
        cab['Content-Type'] = tipo
    metodo = metodo or ('POST' if datos is not None else 'GET')
    pedido = urllib.request.Request(url, data=datos, headers=cab, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ErrorAzure(f'Azure DevOps respondió {e.code}: {e.read().decode(errors="replace")[:400]}') from e


def tipo_de_hijo(org: str, proyecto: str, pat: str) -> str:
    """Scrum: «Product Backlog Item» · Agile: «User Story» · Basic: «Issue». Se pregunta, no se supone."""
    url = f'https://dev.azure.com/{org}/{proyecto}/_apis/wit/workitemtypes?api-version={API}'
    nombres = {t['name'] for t in _pedir(url, pat).get('value', [])}
    if 'Epic' not in nombres:
        raise ErrorAzure(f'El proyecto no tiene el tipo «Epic». Tipos: {sorted(nombres)}')
    for candidato in ('Product Backlog Item', 'User Story', 'Issue'):
        if candidato in nombres:
            return candidato
    raise ErrorAzure(f'No hay un tipo de hijo usable. Tipos: {sorted(nombres)}')


def existentes(org: str, proyecto: str, pat: str) -> dict[str, int]:
    url = f'https://dev.azure.com/{org}/{proyecto}/_apis/wit/wiql?api-version={API}'
    consulta = ('SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project '
                "AND [System.WorkItemType] IN ('Epic', 'User Story', 'Product Backlog Item', 'Issue')")
    ids = [w['id'] for w in _pedir(url, pat, {'query': consulta}).get('workItems', [])]
    vistos: dict[str, int] = {}
    for i in range(0, len(ids), 200):
        lote = ','.join(str(x) for x in ids[i:i + 200])
        detalle = f'https://dev.azure.com/{org}/_apis/wit/workitems?ids={lote}&fields=System.Title&api-version={API}'
        for w in _pedir(detalle, pat).get('value', []):
            vistos[w['fields']['System.Title'].strip()] = w['id']
    return vistos


def _desc_pbi(p: dict, estado: dict, en_sprint: bool) -> tuple[str, str]:
    """Descripción y criterios de aceptación (HTML) de un PBI, con sus citas."""
    citas = {n['id']: n for n in estado.get('necesidades', [])}
    origen = ''.join(f'<li>{escape(i)} (pág. {citas[i]["pagina"]}): «{escape(citas[i]["cita"])}»</li>'
                     for i in p.get('necesidades', []) if i in citas)
    h = (estado.get('historias_refinadas') or {}).get(p['id'])
    partes = []
    if h:
        partes.append(f'Como <b>{escape(h.get("como", ""))}</b> quiero <b>{escape(h.get("quiero", ""))}</b> '
                      f'para <b>{escape(h.get("para", ""))}</b>.')
    if en_sprint:
        partes.append(f'<b>Sprint Goal:</b> {escape(estado["sprint_goal"]["texto"])}')
    partes.append(f'<b>Necesidades de la entrevista:</b><ul>{origen}</ul>')
    criterios = ''
    if h:
        criterios = '<ul>' + ''.join(f'<li>Dado {escape(c.get("dado", ""))}, cuando {escape(c.get("cuando", ""))}, '
                                     f'entonces {escape(c.get("entonces", ""))}</li>' for c in h.get('criterios', [])) + '</ul>'
        inv = h.get('invest') or {}
        if inv:
            criterios += f'<p>INVEST: {"cumple" if inv.get("cumple") else "no cumple: " + escape("; ".join(inv.get("fallas", [])))}</p>'
    return '<br><br>'.join(partes), criterios


def plan(estado: dict) -> list[dict]:
    """Épicas en el orden en que aparecen en el backlog, cada una con sus PBIs."""
    if not estado or not estado.get('backlog'):
        raise ErrorAzure('No hay backlog para grabar: corre el agente primero.')
    pg = (estado.get('product_goal') or {}).get('texto', '')
    sprint = set((estado.get('sprint_goal') or {}).get('pbis', []))
    epicas: dict[str, dict] = {}
    for p in estado['backlog']:
        nombre = (p.get('epica') or 'Sin épica').strip()
        ep = epicas.setdefault(nombre, {'titulo': nombre[:255], 'etiquetas': [ETIQUETA], 'hijos': [],
                                        'descripcion': f'<b>Product Goal:</b> {escape(pg)}'})
        h = (estado.get('historias_refinadas') or {}).get(p['id'])
        desc, criterios = _desc_pbi(p, estado, p['id'] in sprint)
        ep['hijos'].append({'pbi': p['id'],
                            'titulo': f'{p["id"]} · {(h or {}).get("titulo") or p.get("titulo", "")}'[:255],
                            'descripcion': desc, 'criterios': criterios,
                            'etiquetas': [ETIQUETA] + (['Sprint 1'] if p['id'] in sprint else [])
                            + (['refinada'] if h else [])})
    return list(epicas.values())


def _campos(item: dict) -> list[dict]:
    parches = [{'op': 'add', 'path': '/fields/System.Title', 'value': item['titulo']},
               {'op': 'add', 'path': '/fields/System.Description', 'value': item['descripcion']},
               {'op': 'add', 'path': '/fields/System.Tags', 'value': '; '.join(item['etiquetas'])}]
    if item.get('criterios'):
        parches.append({'op': 'add', 'path': '/fields/Microsoft.VSTS.Common.AcceptanceCriteria',
                        'value': item['criterios']})
    return parches


def _actualizar(org: str, pat: str, wid: int, item: dict) -> None:
    url = f'https://dev.azure.com/{org}/_apis/wit/workitems/{wid}?api-version={API}'
    _pedir(url, pat, _campos(item), 'application/json-patch+json', 'PATCH')


def _crear(org: str, proyecto: str, pat: str, tipo: str, item: dict, padre: int | None = None) -> int:
    url = f'https://dev.azure.com/{org}/{proyecto}/_apis/wit/workitems/${urllib.parse.quote(tipo)}?api-version={API}'
    parches = _campos(item)
    if padre is not None:
        parches.append({'op': 'add', 'path': '/relations/-', 'value': {
            'rel': 'System.LinkTypes.Hierarchy-Reverse', 'url': f'https://dev.azure.com/{org}/_apis/wit/workItems/{padre}'}})
    return _pedir(url, pat, parches, 'application/json-patch+json')['id']


def grabar(estado: dict) -> dict:
    """Crea las Épicas y sus hijos. Devuelve qué creó, qué saltó y los enlaces."""
    items = plan(estado)
    org, proyecto, pat = credenciales()
    tipo = tipo_de_hijo(org, proyecto, pat)
    ya = existentes(org, proyecto, pat)
    enlace = lambda i: f'https://dev.azure.com/{org}/{proyecto}/_workitems/edit/{i}'
    creados, saltados = [], []
    for ep in items:
        eid = ya.get(ep['titulo'])
        if eid:
            saltados.append({'titulo': ep['titulo'], 'id': eid, 'url': enlace(eid)})
        else:
            eid = _crear(org, proyecto, pat, 'Epic', ep)
            creados.append({'tipo': 'Epic', 'titulo': ep['titulo'], 'id': eid, 'url': enlace(eid)})
        for h in ep['hijos']:
            if h['titulo'] in ya:
                saltados.append({'titulo': h['titulo'], 'id': ya[h['titulo']], 'url': enlace(ya[h['titulo']])})
                continue
            hid = _crear(org, proyecto, pat, tipo, h, eid)
            creados.append({'tipo': tipo, 'titulo': h['titulo'], 'id': hid, 'url': enlace(hid)})
    return {'proyecto': f'{org}/{proyecto}', 'tipo_hijo': tipo, 'creados': creados, 'saltados': saltados,
            'backlog_url': f'https://dev.azure.com/{org}/{proyecto}/_backlogs'}


class Sincronizador:
    """Graba mientras el agente genera: crea lo nuevo y actualiza lo que cambió desde la última vez.

    Recuerda el id de Azure de cada épica (por nombre) y de cada PBI (por su id P01…), así un PBI que
    se refina cambia de título sin duplicarse. Lo que ya existía en el proyecto antes de la corrida se
    reusa como padre y no se modifica. Un PBI que dividir_historia reemplazó queda con la
    etiqueta «dividida».
    """

    def __init__(self) -> None:
        self.org, self.proyecto, self.pat = credenciales()
        self.tipo = tipo_de_hijo(self.org, self.proyecto, self.pat)
        self.ya = existentes(self.org, self.proyecto, self.pat)
        self.epicas: dict[str, int] = {}
        self.pbis: dict[str, int] = {}
        self.ultimo: dict[int, list] = {}            # lo último enviado de cada work item
        self.ajenos = set(self.ya.values())           # ya estaban antes de la corrida: se reusan, no se tocan
        self.registro: list[dict] = []

    def _url(self, wid: int) -> str:
        return f'https://dev.azure.com/{self.org}/{self.proyecto}/_workitems/edit/{wid}'

    def _poner(self, wid: int | None, tipo: str, item: dict, padre: int | None = None) -> tuple[int, str]:
        """Crea el work item si no hay id; si lo hay y cambió, lo actualiza. Devuelve (id, qué hizo)."""
        if wid in self.ajenos:
            return wid, ''
        if wid is None:
            wid = _crear(self.org, self.proyecto, self.pat, tipo, item, padre)
            hecho = 'creado'
        elif self.ultimo.get(wid) != _campos(item):
            _actualizar(self.org, self.pat, wid, item)
            hecho = 'actualizado'
        else:
            return wid, ''
        self.ultimo[wid] = _campos(item)
        self.registro.append({'tipo': tipo, 'titulo': item['titulo'], 'id': wid, 'url': self._url(wid), 'hecho': hecho})
        return wid, hecho

    def sincronizar(self, estado: dict) -> list[dict]:
        """Lleva a Azure el estado actual. Devuelve solo los cambios de esta llamada."""
        antes = len(self.registro)
        if not estado or not estado.get('backlog'):
            return []
        for ep in plan(estado):
            eid = self.epicas.get(ep['titulo']) or self.ya.get(ep['titulo'])
            eid, _ = self._poner(eid, 'Epic', ep)
            self.epicas[ep['titulo']] = eid
            for h in ep['hijos']:
                hid = self.pbis.get(h['pbi']) or self.ya.get(h['titulo'])
                self.pbis[h['pbi']], _ = self._poner(hid, self.tipo, h, eid)
        vigentes = {p['id'] for p in estado['backlog']}
        for pid, wid in list(self.pbis.items()):
            if pid not in vigentes:
                previo = self.ultimo.get(wid) or []
                titulo = next((p['value'] for p in previo if p['path'] == '/fields/System.Title'), pid)
                self._poner(wid, self.tipo, {'titulo': titulo, 'etiquetas': [ETIQUETA, 'dividida'],
                                             'descripcion': f'{escape(pid)} se dividió en historias más pequeñas.'})
                del self.pbis[pid]
        return self.registro[antes:]

    def resumen(self) -> dict:
        return {'proyecto': f'{self.org}/{self.proyecto}', 'tipo_hijo': self.tipo, 'cambios': self.registro,
                'backlog_url': f'https://dev.azure.com/{self.org}/{self.proyecto}/_backlogs'}
