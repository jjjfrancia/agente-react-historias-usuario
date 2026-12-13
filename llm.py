"""Llamada al modelo con LiteLLM: el mismo código sirve para Claude, Gemini u otro proveedor.

El modelo NO tiene valor por omisión: se fija con la variable de entorno AGENTE_MODELO, por ejemplo
    AGENTE_MODELO=anthropic/claude-sonnet-5-5      (con ANTHROPIC_API_KEY)
    AGENTE_MODELO=gemini/gemini-2.5-flash          (con GEMINI_API_KEY)
    AGENTE_MODELO=openai/nvidia/nemotron-3-ultra-550b-a55b   (Nemotron por NIM, con NVIDIA_NIM_API_KEY)
Así nadie gasta en un modelo de pago sin haberlo elegido.
"""
from __future__ import annotations

import json
import os
import re

MAX_TOKENS = int(os.getenv('AGENTE_MAX_TOKENS', '2000'))
TIEMPO_LIMITE = int(os.getenv('AGENTE_TIMEOUT', '180'))    # segundos por llamada al modelo
REINTENTOS = int(os.getenv('AGENTE_REINTENTOS', '2'))


class SinModelo(RuntimeError):
    pass


def modelo() -> str:
    m = os.getenv('AGENTE_MODELO', '').strip()
    if not m:
        raise SinModelo('Falta AGENTE_MODELO (por ejemplo anthropic/claude-sonnet-5-5 o '
                        'gemini/gemini-2.5-flash) y la clave del proveedor en el entorno.')
    return m


class Gasto:
    """Tokens de entrada y salida acumulados en la corrida."""

    def __init__(self) -> None:
        self.entrada = 0
        self.salida = 0
        self.llamadas = 0

    def sumar(self, respuesta) -> None:
        uso = getattr(respuesta, 'usage', None)
        self.llamadas += 1
        if uso:
            self.entrada += getattr(uso, 'prompt_tokens', 0) or 0
            self.salida += getattr(uso, 'completion_tokens', 0) or 0

    def __str__(self) -> str:
        return f'{self.llamadas} llamadas · {self.entrada} tokens de entrada · {self.salida} de salida'


GASTO = Gasto()


def completar(mensajes: list[dict], tools: list[dict] | None = None):
    """Un turno del modelo. Devuelve el mensaje del asistente (con tool_calls si pidió tools)."""
    import litellm
    kw = dict(model=modelo(), messages=mensajes, max_tokens=MAX_TOKENS, temperature=0.2,
              timeout=TIEMPO_LIMITE, num_retries=REINTENTOS)   # sin límite, una llamada colgada frena todo
    if kw['model'].startswith('openai/nvidia/'):          # Nemotron por NVIDIA NIM (API compatible con OpenAI)
        kw['api_base'] = os.getenv('AGENTE_API_BASE', 'https://integrate.api.nvidia.com/v1')
        kw['api_key'] = os.getenv('NVIDIA_NIM_API_KEY')
    if tools:
        kw['tools'] = tools
    respuesta = litellm.completion(**kw)
    GASTO.sumar(respuesta)
    return respuesta.choices[0].message


REPARACIONES_JSON = 2


def llamar_json(system: str, usuario: str) -> dict:
    """Pide una respuesta en JSON. Si llega mal formado, le devuelve el error al modelo para que lo corrija."""
    mensajes = [{'role': 'system', 'content': system}, {'role': 'user', 'content': usuario}]
    for intento in range(REPARACIONES_JSON + 1):
        crudo = completar(mensajes).content or ''
        try:
            return parse_json(crudo)
        except ValueError as e:                       # json.JSONDecodeError es un ValueError
            if intento == REPARACIONES_JSON:
                raise ValueError(f'JSON inválido tras {REPARACIONES_JSON} correcciones: {e}') from e
            mensajes += [{'role': 'assistant', 'content': crudo},
                         {'role': 'user', 'content': f'Tu respuesta no es JSON válido ({e}). Devuelve SOLO el '
                                                     'objeto JSON completo y corregido, sin texto alrededor.'}]
    raise AssertionError('inalcanzable')


def parse_json(crudo: str) -> dict:
    """Acepta el JSON envuelto en ```json o con texto alrededor; falla si no hay un objeto."""
    texto = re.sub(r'^```(?:json)?\s*|\s*```$', '', crudo.strip())
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        ini, fin = texto.find('{'), texto.rfind('}')
        if ini == -1 or fin <= ini:
            raise ValueError(f'El modelo no devolvió JSON: {crudo[:200]!r}')
        return json.loads(texto[ini:fin + 1])
