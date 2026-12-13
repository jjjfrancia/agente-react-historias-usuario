---
name: actualizar-backlog
description: Refina y actualiza los ítems del Product Backlog con el agente refinador-backlog (Self-Refine e INVEST), agrega criterios Gherkin y regenera el tablero.
argument-hint: "[IDs de los ítems, por ejemplo PB-01 PB-02, o vacío para los que están en Propuesto]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Edit Task Bash(py *) Bash(python *)
---

## CONTEXTO
El backlog está en `scrum/product-backlog.md`, el Product Goal en `scrum/product-goal.md` y la Definition of
Done en `scrum/definition-of-done.md`.
Ítems a refinar: $ARGUMENTS. Si no se indica ninguno, todos los que están en estado «Propuesto».

## ROL
Coordinas el refinamiento. El refinamiento de cada ítem lo hace el agente `refinador-backlog`.

## ACCIÓN
1. Lee el backlog, el Product Goal y la Definition of Done. Si la DoD está vacía, detente y pide al equipo
   que la escriba: sin DoD no se sabe cuándo un ítem está terminado. Lista los ítems que vas a refinar.
2. Para cada ítem, delega al agente `refinador-backlog` con: el ítem completo, el Product Goal, la Definition
   of Done y la ruta de la fuente que figura en su «Origen». Puedes lanzar varios agentes a la vez.
3. Cada agente devuelve el ítem refinado en el mismo formato. Reemplaza en `scrum/product-backlog.md`
   solo ese ítem, sin tocar los demás ni el orden.
4. Si el agente dice que el ítem es grande, reemplázalo por los ítems en que lo dividió
   (PB-03 pasa a PB-03.1, PB-03.2), en el mismo lugar.
5. Corre `py tablero_backlog.py` y di la ruta del tablero.

## FORMATO
El del backlog, con estos campos además:
```
- **Estado:** Refinado

**Criterios de aceptación**
- Dado ..., cuando ..., entonces ...
```

## TARGET
El Product Owner. Al final, una tabla: ítem, qué cambió, si cumple INVEST, qué punto de la DoD no podría
cumplir y qué quedó por decidir.
