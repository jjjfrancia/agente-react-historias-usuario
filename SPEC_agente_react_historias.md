# Spec: agente ReAct que genera y refina el Product Backlog

Este documento describe lo que tienes que construir. Síguelo requisito por requisito: escribe la
prueba, escribe el código, corre la prueba y pasa al siguiente. La carpeta `agenteREACT` tiene una
implementación de referencia para comparar al final, no para copiar.

## 1. Objetivo

Construir un agente que lea una entrevista con un cliente (PDF) y produzca, en este orden:

1. Las **necesidades** del cliente, cada una con su cita literal y la página.
2. El **Product Goal**.
3. El **Product Backlog**, generado con **Tree of Thoughts**.
4. El **Sprint Goal** del primer Sprint.
5. Los **3 primeros PBIs refinados** como historias de usuario, mejorados con **Self-Refine** y
   revisados con reglas **INVEST**.

Además, una página web muestra el proceso y el pensamiento del agente, y un botón graba el resultado
en Azure DevOps.

## 2. El caso

Un sistema de punto de venta con cierre de caja para una bodega. La entrevista es **simulada**:

- `datos/entrevista_simulada.md`: el texto de la entrevista.
- `generar_pdf.py`: la convierte en `datos/entrevista_pos.pdf` (fpdf2, pie «Página N»).

Regla del caso: **lo que no dice la entrevista no existe para el backlog.** Lo que el entrevistador
dejó fuera de alcance no se registra.

## 3. Estructura de archivos

| Archivo | Responsabilidad |
|---|---|
| `llm.py` | Única puerta al modelo: llamada con tools, llamada que devuelve JSON, gasto de tokens |
| `prompts.py` | Todos los prompts, escritos con CRAFT |
| `tools/lectura.py` | Leer el PDF, buscar texto, comprobar que una cita existe |
| `tools/backlog.py` | El estado del agente y su guardado en `salidas/` |
| `tools/tot.py` | Tree of Thoughts del backlog |
| `tools/refinamiento.py` | Product Goal, Sprint Goal, Self-Refine e INVEST |
| `tools/catalogo.py` | Los esquemas de los tools y la función que los ejecuta |
| `agente.py` | El bucle ReAct |
| `servidor.py` | Servidor web local y API |
| `web/` | La página (`index.html`, `estilos.css`, `app.js`) |
| `azure_devops.py` | Grabar épicas y PBIs en Azure DevOps |
| `tests/` | Pruebas unitarias con pytest |

## 4. Requisitos

### R1. Modelo configurable

- El modelo se lee de la variable `AGENTE_MODELO` con el formato de LiteLLM
  (`proveedor/modelo`). Si no está definida, el programa se detiene con un mensaje claro. **No hay
  modelo por omisión** en el código.
- Cada llamada tiene tiempo límite (`AGENTE_TIMEOUT`, 180 s) y reintentos (`AGENTE_REINTENTOS`, 2).
- Se cuentan las llamadas y los tokens de entrada y salida.
- `llamar_json(system, usuario)` devuelve un diccionario. Si el modelo responde JSON mal formado, se
  le devuelve el error y se le pide corregirlo, hasta 2 veces.
- Algunos modelos (por ejemplo Nemotron) dejan su razonamiento en `reasoning_content` y no en
  `content`: el agente debe leer los dos.

**Acepta si:** sin `AGENTE_MODELO` falla con mensaje; un JSON roto seguido de uno válido termina bien.

### R2. Lectura de la entrevista

- `leer_pagina(n)` devuelve el texto de la página n, sin el pie «Página N».
- `buscar(patron)` devuelve fragmentos literales con su página (regex, sin distinguir mayúsculas).
- `cita_existe(cita, pagina)` dice si la cita está **literal** en esa página, después de normalizar
  espacios, mayúsculas y comillas.

**Acepta si:** una cita copiada del PDF se acepta y una cita parafraseada se rechaza.

### R3. Estado del agente

Un objeto `Estado` guarda: la entrevista, las necesidades, el Product Goal, el árbol del Tree of
Thoughts, el backlog, el Sprint Goal y las historias. Se guarda en `salidas/backlog.json` y
`salidas/backlog.md`.

`registrar_necesidad(texto, cita, pagina)`:
- rechaza la cita si no está literal en esa página;
- rechaza una necesidad repetida;
- asigna ids N01, N02…

### R4. Product Goal primero

- `definir_product_goal` pide al modelo un Product Goal a partir de las necesidades registradas, con
  las necesidades que lo sostienen.
- Se rechazan los ids de necesidades que no existen.
- **No se puede generar el backlog sin Product Goal.** Lo controla el código, no el prompt.

### R5. Product Backlog con Tree of Thoughts

1. **Nivel 1:** el modelo propone 3 ramas, cada una una forma distinta de organizar el backlog en
   épicas, con las necesidades que cubre cada épica.
2. **Evaluación de cada rama:**
   - cobertura = necesidades cubiertas / total, **calculada por el código**;
   - aporte al Product Goal e independencia entre épicas, de 1 a 5, **juzgados por el modelo**;
   - puntaje = 0,4 · cobertura + 0,3 · aporte / 5 + 0,3 · independencia / 5.
3. Se **poda** la rama peor.
4. **Nivel 2:** las 2 ramas que quedan se expanden a PBIs, se evalúan otra vez y se **elige 1**.
5. Los ids de necesidades que el modelo invente se descartan y se registran. Los puntajes fuera de
   1..5 se recortan.
6. El árbol completo, con las ramas podadas y el motivo, queda en el estado. Los PBIs reciben ids
   P01, P02…

**Acepta si:** con un modelo de prueba que devuelve 3 ramas, la peor queda podada, se elige 1 y un
id inventado no llega al backlog.

### R6. Sprint Goal

`definir_sprint_goal(items)` arma el contexto con las **entidades de negocio** que el modelo
necesita: el Product Goal, los PBIs elegidos con su épica y, para cada necesidad que cubren, lo que
dijo el cliente con su cita y página. El modelo devuelve el Sprint Goal y por qué esos PBIs.

### R7. Refinamiento con Self-Refine

Para cada uno de los 3 primeros PBIs del Sprint:

1. **Borrador:** historia «Como / quiero / para», al menos 3 criterios Dado / Cuando / Entonces, y la
   cita del cliente con su página.
2. **Crítica:** reglas INVEST del código (R8) más la crítica del modelo. Si la cita no está literal
   en el PDF, se agrega como falla.
3. **Mejora:** el modelo corrige solo lo que dice la crítica.
4. Se repite hasta 2 rondas o hasta que la crítica apruebe sin fallas. Las rondas quedan guardadas.

### R8. INVEST en código

`evaluar_invest(historia)` falla si:
- falta «como», «quiero» o «para»;
- hay menos de 3 criterios, o un criterio sin dado, cuando o entonces;
- un «entonces» usa palabras vagas («rápido», «fácil», «amigable»…) sin un número;
- «quiero» une dos funciones con « y », o hay más de 7 criterios: la historia es **grande**.

`dividir_historia` parte una historia grande en 2 o 3 (P03.1, P03.2…) y actualiza el Sprint.

### R9. Los prompts usan CRAFT

Cada prompt tiene, en este orden: **CONTEXTO, ROL, ACCIÓN, FORMATO, TARGET**. Los prompts son:
AGENTE (bucle ReAct), PRODUCT_GOAL, TOT_RAMAS, TOT_EVALUAR, TOT_EXPANDIR, SPRINT_GOAL, REFINAR,
CRITICAR, MEJORAR y DIVIDIR.

**Prohibido escribir valores del caso dentro de un prompt** (medios de pago, nombres de personas,
nombres de épicas). El prompt da la estructura y el criterio; los valores salen de la entrevista.

**Acepta si:** una prueba recorre todos los prompts y comprueba el orden de las secciones CRAFT y que
no aparezca ninguno de los valores prohibidos.

### R10. Tools y bucle ReAct

Nueve tools con esquema JSON (formato OpenAI):

| Tool | Argumentos |
|---|---|
| `leer_pagina` | `n` |
| `buscar_en_entrevista` | `patron` |
| `registrar_necesidad` | `texto`, `cita`, `pagina` |
| `definir_product_goal` | ninguno |
| `generar_backlog_tot` | ninguno |
| `definir_sprint_goal` | `items` |
| `refinar_historia` | `pbi_id` |
| `validar_invest` | `pbi_id` |
| `dividir_historia` | `pbi_id` |

El bucle:
1. Se envían al modelo el prompt AGENTE, el historial y los tools.
2. Si el modelo pide un tool, el código lo ejecuta y devuelve el resultado como observación (cortada
   a 4.000 caracteres).
3. Un tool que no existe o un argumento que falta se devuelve como error, sin detener el agente.
4. Si el modelo responde sin pedir tools, terminó.
5. Hay un tope de pasos (`AGENTE_MAX_PASOS`, 90).
6. Cada paso emite eventos `pensamiento`, `accion`, `observacion` y al final `final`, y se escribe en
   `salidas/traza_react.jsonl`.

**Acepta si:** con un modelo de prueba que pide 2 tools y luego responde, los eventos salen en ese
orden y la traza tiene las líneas.

### R11. Página web

`servidor.py` sirve `web/` en `http://localhost:8620/` y expone:

- `POST /api/correr` con `{"azure": "inicio" | "final"}`: inicia la corrida en segundo plano.
  **Solo el usuario la inicia, con el botón «Correr agente».** Por defecto, `inicio`.
- `GET /api/estado?desde=N`: eventos desde N, estado actual, gasto y si sigue corriendo.
- `POST /api/azure`: graba en Azure DevOps (R12). Se rechaza mientras la corrida sigue.

La página muestra:
1. **Diagrama del proceso** (entrevista, necesidades, Product Goal, Tree of Thoughts, Sprint Goal,
   refinamiento, INVEST), con la etapa actual resaltada y el ciclo Pensar / Actuar / Observar.
2. **Pensamiento del agente:** la línea de tiempo de pensamientos, acciones y observaciones.
3. **Resultados:** Product Goal, tablas del Tree of Thoughts, backlog, Sprint Goal, historias con sus
   rondas de Self-Refine e INVEST, y necesidades con cita.

Se actualiza cada 1,5 s mientras corre y cada 5 s cuando no. **No pide aprobación del Product Backlog.** El botón de Azure DevOps dice
por qué está apagado («espera a que termine la corrida», «no hay backlog todavía»).

### R12. Azure DevOps

- Una **épica** por épica del backlog; un **Product Backlog Item** hijo por cada PBI.
- El PBI lleva sus necesidades con cita. Los del Sprint llevan la etiqueta «Sprint 1» y el Sprint
  Goal. Los refinados llevan «Como / quiero / para» y los criterios en *Acceptance Criteria*.
- API REST 7.0 con PAT.
- Junto al botón «Correr agente», un selector decide **cuándo** se graba:
  - **Desde el inicio** (por defecto): después de cada tool que cambia el backlog
    (`generar_backlog_tot`, `definir_sprint_goal`, `refinar_historia`, `validar_invest`,
    `dividir_historia`) se graba lo nuevo y se actualiza lo que cambió, y una vez más al terminar.
    Cada PBI se reconoce por su id (P01…), así al refinarlo se actualiza el mismo work item y no se
    duplica. Un PBI dividido queda con la etiqueta «dividida». Si faltan las credenciales, la corrida
    no empieza y la página dice por qué. Un fallo de Azure se muestra en la línea de tiempo y no
    detiene al agente.
  - **Al final**: el botón «Grabar en Azure DevOps» se enciende al terminar la corrida, pide
    confirmación y graba todo de una vez.
- En los dos modos, lo que ya existía en el proyecto antes de la corrida se reusa y no se modifica.

## 5. Claves y configuración

Todo va en un archivo `.env` en la carpeta del agente. Copia `.env.example` como `.env` y llénalo:

```
AGENTE_MODELO=openai/nvidia/nemotron-3-ultra-550b-a55b
NVIDIA_NIM_API_KEY=...
AZDO_ORG=tu-organizacion
AZDO_PROJECT=tu-proyecto
AZDO_PAT=...
```

- `.env` está en `.gitignore`: las claves **nunca** van en el código ni en el repositorio.
- Para otro modelo cambia `AGENTE_MODELO` y pon la clave de ese proveedor (`ANTHROPIC_API_KEY`,
  `GEMINI_API_KEY`…).
- El PAT de Azure DevOps necesita el permiso *Work Items: Read & Write*.
- Después de cambiar `.env`, cierra la ventana del servidor y vuelve a abrir `abrir_pagina.bat`.

## 6. Pruebas

- Todas las pruebas son unitarias, con pytest, y usan un **modelo de prueba** que devuelve respuestas
  fijas: no gastan tokens. Los datos de prueba (páginas sintéticas) solo van en `tests/`.
- Mínimo una prueba por requisito R1 a R12.
- La prueba de punta a punta es la corrida real con el botón «Correr agente».

## 7. Definición de terminado

1. `pytest` pasa completo.
2. Una corrida real termina con: necesidades con cita, Product Goal, backlog elegido por Tree of
   Thoughts, Sprint Goal y 3 historias refinadas que cumplen INVEST.
3. Cada cita de las historias está literal en el PDF.
4. En modo «desde el inicio», Azure DevOps se llena mientras el agente genera y las historias
   refinadas actualizan su mismo PBI; en modo «al final», el botón graba todo y una segunda vez no
   crea duplicados.
5. Ningún prompt contiene valores del caso.

## 8. Cómo correrlo

```
pip install -r requirements.txt
py generar_pdf.py
abrir_pagina.bat
```

En la página: elige cuándo grabar en Azure DevOps y pulsa **Correr agente**.
