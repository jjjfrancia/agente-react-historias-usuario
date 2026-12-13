# Agente ReAct: historias de usuario para un punto de venta con cierre de caja

Un agente ReAct lee una entrevista con la usuaria (PDF), registra sus necesidades con cita literal,
propone el Product Goal (que aprueba el Product Owner), construye el Product Backlog con Tree of
Thoughts, define el primer Sprint Goal y refina los 3 primeros elementos.

La entrevista es simulada, con fines didácticos (`datos/entrevista_simulada.md`).

## Cómo se corre

```
py -3.14 -m pip install -r requirements.txt
py -3.14 generar_pdf.py                         # datos/entrevista_pos.pdf
set AGENTE_MODELO=anthropic/claude-sonnet-5-5   # o gemini/gemini-2.5-flash, con su clave
set ANTHROPIC_API_KEY=...                        # o GEMINI_API_KEY=...
py -3.14 agente.py
```

Durante la corrida el agente se detiene a pedir la aprobación del Product Goal: Enter lo aprueba,
otro texto lo corrige y `n` lo rechaza.

Pruebas unitarias (sin modelo, cero tokens): `py -3.14 -m pytest tests -q`

## Qué hace cada archivo

| Archivo | Pieza | Qué hace |
|---|---|---|
| `agente.py` | Cliente | Bucle ReAct: manda pedido y tools al modelo, ejecuta el tool pedido, devuelve el resultado, guarda la traza |
| `llm.py` | Modelo | Llamada con LiteLLM; el modelo se elige con `AGENTE_MODELO` |
| `prompts.py` | Modelo | Instrucciones: estructura y reglas, ningún valor del resultado |
| `tools/catalogo.py` | Tools | Esquemas que ve el modelo y despachador que los ejecuta |
| `tools/lectura.py` | Tools | `leer_pagina`, `buscar_en_entrevista`, verificación de citas (pdfplumber) |
| `tools/backlog.py` | Tools | Estado, `registrar_necesidad`, salidas `backlog.md` y `backlog.json` |
| `tools/tot.py` | Tools | `generar_backlog_tot`: 3 ramas, evaluación, poda, expansión y elección |
| `tools/refinamiento.py` | Tools | `definir_product_goal`, `definir_sprint_goal`, `refinar_historia`, `validar_invest`, `dividir_historia` |
| `generar_pdf.py` | Datos | Convierte la entrevista en PDF |

## Salidas (`salidas/`)

- `backlog.md`: Product Goal, Sprint Goal, necesidades con cita, backlog ordenado y elementos refinados.
- `backlog.json`: lo mismo, más el árbol completo del Tree of Thoughts con las ramas descartadas.
- `traza_react.jsonl`: cada paso del agente: pensamiento, tool, argumentos y observación.
