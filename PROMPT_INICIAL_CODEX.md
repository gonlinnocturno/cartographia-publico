> **SUSTITUIDO (2026-10-17).** Era el prompt de Codex/Sol. Se conserva sin editar como historia; **no
> ejecutes sus instrucciones**. El flujo vigente es exclusivamente Claude:
> [ADR-0014](docs/adr/0014-equipo-exclusivamente-claude.md) y `docs/SESSION_PROTOCOL.md`.

# Prompt y pautas para Codex — Proyecto Cartographia

Codex = **GPT-5.6 Sol, pestaña Codex** (con acceso al repo). El repositorio es la
**única fuente de verdad**: `gonlinnocturno/cartographia` (o la copia local
`C:\Users\jade_\Documents\Empresa\cartographia\`). Nada de zips sueltos.

---

## Prompt de arranque (pégalo al empezar cualquier sesión de Codex)

```text
Trabajas en el repositorio Cartographia (rama main), la única fuente de verdad.

Lee primero, en este orden, antes de tocar nada:
1. CODEX_HANDOFF.md  (el bloque "⚡ ACTUALIZACIÓN" del principio = estado real)
2. AGENTS.md          (reglas técnicas del código)
3. docs/WORKFLOW_IA.md (proceso; sobre todo la sección 3: Definition of Done)
4. docs/TRASPASOS.md   (el último bloque = qué se hizo y qué queda)
5. El archivo docs/TAREA_CODEX_*.md más reciente = tu tarea concreta

Ejecuta ESA tarea, una sola, acotada. Verifica ejecutando, no describiendo.

Reglas:
- Núcleo Python (src/) independiente de Blender/Houdini/Unreal.
- No sustituyas el detalle imprimible por materiales, normales ni Bump.
- No mezcles cambios de adaptadores DCC con cambios del núcleo en un mismo commit.
- No afirmes que algo se probó si no lo ejecutaste. Adjunta cifras/comandos reales.
- Si algo se sale del alcance de la tarea, dilo y párate. No improvises "mejoras".

Cierra la sesión SIEMPRE con:
- nota en CHANGELOG.md si hubo cambio relevante,
- commit (mensaje: qué y por qué),
- nuevo bloque de traspaso en docs/TRASPASOS.md (formato de WORKFLOW_IA.md §4),
- git push a origin.
```

---

## Cómo dar una tarea nueva a Codex (patrón)

No le digas "continúa" ni "mejora el proyecto". Dale **una tarea cerrada y
verificable**, con criterio de terminado. Plantilla:

```text
Tarea: <verbo + objeto concreto, p. ej. "añade la estrategia 'ruins_arch' en
strategies.py con su receta y test">
Contexto: <por qué, y qué NO tocar>
Verificación exigida: <qué comando debe pasar y qué debe salir — p. ej.
"pytest en verde + STL watertight con trimesh + dimensiones dentro de la receta">
Terminado cuando: <checklist del Definition of Done aplicable>
```

## Buenas y malas señales

| ✅ Buena tarea para Codex | ❌ Evítalo |
|---|---|
| "Genera rock_formation a voxel 0.35 y valida con trimesh" | "Haz que se vea más profesional" |
| "Arregla el bug X con esta traza, añade test" | "Continúa donde lo dejaste" |
| "Añade categoría Y con receta y test" | "Reimplementa el sistema" |
| Algo comprobable con un comando | Algo que solo se puede "opinar" |

## Reparto con Claude (resumen; detalle en docs/WORKFLOW_IA.md)

- **Codex (Sol 5.6):** implementación acotada dentro del repo, con tests. Ejecuta
  y verifica solo.
- **Claude:** integración entre herramientas (Blender/Houdini/Unreal/web),
  verificación pesada (headless, renders), y visto bueno final antes de "hecho".
- **Sol pestaña chat (sin repo):** segunda opinión y tutoría de interfaz. No
  diseña arquitectura ni reescribe.
- **Usuario:** decide qué construir, en qué orden y cuándo está listo.

---

## Objetivo de fondo (no perderlo de vista)

El sistema técnico ya funciona (12 categorías, malla imprimible, selección de
candidatos v5.1, adaptadores DCC verificados). El salto pendiente es de
**calidad artística**: biblioteca de assets maestros esculpidos y recetas de
estilo más específicas, para acercarse a una colección comercial. Se llega ahí
por tareas acotadas y verificadas, no por saltos de versión sin ejecutar.
