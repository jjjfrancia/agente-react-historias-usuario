# Kit de Product Backlog para Claude Code

Genera el Product Backlog desde una entrevista, lo refina con agentes de Claude y asocia cada ítem a su
prototipo. Todo se ve en un tablero web.

## 1. Instalar

Copia el contenido de esta carpeta en la carpeta de tu proyecto:

```
tu-proyecto/
├── .claude/
│   ├── skills/generar-backlog/       /generar-backlog
│   ├── skills/actualizar-backlog/    /actualizar-backlog
│   ├── skills/asociar-prototipos/    /asociar-prototipos
│   └── agents/refinador-backlog.md   agente que refina cada ítem
├── scrum/                            Product Goal, Sprint Goal y Product Backlog
├── prototipos/                       aquí pones tus prototipos (PNG, JPG o HTML)
└── tablero_backlog.py                genera el tablero web
```

Necesitas Claude Code y Python 3.10 o superior. El tablero no necesita librerías extra.

## 2. Usar, en este orden

Abre Claude Code en la carpeta del proyecto (`claude`) y escribe:

1. **Generar el backlog** a partir de tu entrevista o requerimientos:
   ```
   /generar-backlog datos/entrevista.pdf
   ```
   Escribe `scrum/product-goal.md` y `scrum/product-backlog.md`, con los ítems en estado «Propuesto».

2. **Refinar y actualizar** con los agentes:
   ```
   /actualizar-backlog
   ```
   Sin argumentos refina todos los «Propuesto». Para unos ítems: `/actualizar-backlog PB-01 PB-02`.
   Cada ítem lo refina el agente `refinador-backlog` con Self-Refine e INVEST y queda en «Refinado»,
   con criterios Dado / cuando / entonces.

3. **Asociar los prototipos**: pon tus pantallas en `prototipos/` y escribe:
   ```
   /asociar-prototipos
   ```
   Anota cada prototipo en el ítem que muestra y avisa de lo que quedó sin asociar.

Cada skill regenera el tablero al terminar.

## 3. Ver el tablero

```
py tablero_backlog.py
```

Abre `tablero/index.html` en el navegador. Muestra el Product Goal y el Sprint Goal, los ítems en columnas
por estado (Propuesto, Refinado, Listo, En Sprint, Hecho), con su historia, criterios y prototipo, y avisa de:
- ítems sin prototipo,
- prototipos que ningún ítem enlaza,
- enlaces a archivos que no existen.

## 4. Formato de un ítem

`scrum/product-backlog.md` es la única fuente de verdad. Puedes editarlo a mano; el tablero lo lee así:

```
### PB-01 · Cerrar la caja del turno
- **Épica:** Cierre de caja
- **Estado:** Refinado
- **Sprint:** 1
- **Prototipo:** prototipos/cierre.png
- **Spec:** specs/pb-01.md
- **Origen:** «Cerrar la caja y saber si cuadra» (entrevista, pág. 4)

**Historia:** Como dueña, quiero ver la diferencia del turno, para saber cuánto falta.

**Criterios de aceptación**
- Dado un turno abierto, cuando lo cierro, entonces veo el monto esperado, el contado y la diferencia.
```

El orden de los ítems en el archivo es el orden del backlog, y lo decide el Product Owner.
