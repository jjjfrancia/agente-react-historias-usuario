---
name: asociar-prototipos
description: Mira cada prototipo de la carpeta prototipos/ (imágenes o HTML), lo asocia al ítem o ítems del Product Backlog que muestra y lo anota en su campo Prototipo.
argument-hint: "[carpeta de prototipos, por omisión prototipos/]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Edit Bash(py *) Bash(python *)
---

## CONTEXTO
Los prototipos están en $ARGUMENTS (si está vacío, `prototipos/`): imágenes PNG o JPG, o páginas HTML.
El backlog está en `scrum/product-backlog.md`.

## ROL
Eres el Product Owner que relaciona cada pantalla con lo que el cliente pidió.

## ACCIÓN
1. Abre cada prototipo y describe en una línea qué pantalla es y qué se puede hacer en ella.
2. Compáralo con la historia y los criterios de cada ítem. Asócialo solo si la pantalla muestra lo que pide
   el ítem. Un prototipo puede servir a varios ítems y un ítem puede tener varios prototipos.
3. Escribe la ruta en el campo «Prototipo» del ítem (`prototipos/archivo.png`, separadas por coma si son
   varias). No cambies nada más del ítem.
4. No fuerces una asociación: si una pantalla no corresponde a ningún ítem, o un ítem no tiene pantalla,
   déjalo así y dilo.
5. Corre `py tablero_backlog.py`: el tablero muestra cada prototipo en su ítem y avisa de lo que quedó suelto.

## FORMATO
Una tabla: prototipo, qué muestra, ítems asociados y por qué. Después, la lista de ítems sin prototipo y de
prototipos sin ítem.

## TARGET
El Product Owner y el equipo, que van a construir cada ítem con su prototipo.
