# Agente ReAct: historias de usuario para un punto de venta con cierre de caja

Un agente ReAct lee una entrevista con la usuaria (PDF), registra sus necesidades con cita literal,
propone el Product Goal (que aprueba el Product Owner), construye el Product Backlog con Tree of
Thoughts, define el primer Sprint Goal y refina los 3 primeros elementos.

La entrevista es simulada, con fines didácticos (`datos/entrevista_simulada.md`).

## Cómo se corre

1. Instala lo necesario y genera el PDF de la entrevista:
   ```
   py -3.14 -m pip install -r requirements.txt
   py -3.14 generar_pdf.py
   ```
2. Copia `.env.example` como `.env`, en esta misma carpeta, y pon el modelo y tus claves.
3. Abre `abrir_pagina.bat`: se abre la página en http://localhost:8620/. Elige cuándo grabar en
   Azure DevOps y pulsa **Correr agente**.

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
