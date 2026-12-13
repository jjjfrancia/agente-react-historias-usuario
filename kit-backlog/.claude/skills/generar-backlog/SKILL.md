---
name: generar-backlog
description: Lee una entrevista, notas o requerimientos y genera el Product Goal y el Product Backlog completo en scrum/, eligiendo con Tree of Thoughts cómo organizarlo en épicas.
argument-hint: "[ruta de la entrevista o del documento de requerimientos]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Write Edit Bash(py *) Bash(python *)
---

## CONTEXTO
La fuente es $ARGUMENTS (PDF, Markdown o texto). Lo que no dice la fuente no existe para este backlog.
Si ya existe `scrum/product-backlog.md`, léelo: no dupliques ítems y continúa su numeración.

## ROL
Eres un Product Owner experto en Scrum y en historias de usuario. Propones; el Product Owner decide el orden.

## ACCIÓN
1. Lee la fuente completa. Anota cada necesidad con su cita literal y la página o sección.
   Lo que la fuente deja fuera de alcance no se anota.
2. Escribe el Product Goal en `scrum/product-goal.md`: una frase con el resultado de negocio que se busca,
   sacada de lo que dijo el cliente.
3. Tree of Thoughts para organizar el backlog:
   - Propón 3 formas distintas de agruparlo en épicas.
   - Evalúa cada una: cuántas necesidades cubre (cuéntalas), cuánto acerca al Product Goal (1 a 5) y si las
     épicas se pueden entregar por separado (1 a 5).
   - Descarta la peor, compara las otras dos ya convertidas en ítems y elige una. Di por qué.
4. Escribe `scrum/product-backlog.md` con el formato de abajo, ordenado por valor para el Product Goal.
   Todos los ítems quedan en estado «Propuesto».
5. Si `scrum/definition-of-done.md` no tiene puntos, dilo al final: la escribe el Scrum Team antes de refinar.
6. Corre `py tablero_backlog.py` para generar el tablero y di la ruta de `tablero/index.html`.

## FORMATO
```
# Product Backlog

## Ítems

### PB-01 · Título breve y accionable
- **Épica:** nombre de la épica
- **Estado:** Propuesto
- **Prototipo:** sin prototipo
- **Origen:** «cita literal» (fuente, pág. N)

**Historia:** Como [rol], quiero [funcionalidad], para [valor].
```
Un ítem por necesidad o grupo pequeño de necesidades. Sin criterios todavía: los agrega `/actualizar-backlog`.

## TARGET
El Product Owner, que revisa y ordena, y el equipo, que necesita ítems claros. Al final muestra:
las 3 ramas con su evaluación, la elegida, cuántos ítems quedaron y las necesidades que no entraron.
