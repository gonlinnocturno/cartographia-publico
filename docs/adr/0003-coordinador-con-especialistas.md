# ADR-0003: Coordinador con especialistas, no red de agentes iguales

- **Estado:** Aceptada
- **Fecha:** 2026-08-03
- **Decide:** Usuario, a propuesta de Sol
- **Afecta a:** `docs/MULTI_AGENT_AUTOMATION.md`; `.claude/agents/`; ROADMAP fase 7

## Contexto

El proyecto pasa a usar varios modelos con superficies distintas. Hace falta
decidir la topología antes de automatizar nada, porque una topología mal elegida
se vuelve muy cara de cambiar cuando ya hay agentes corriendo.

## Opciones consideradas

1. **Red de agentes con permisos equivalentes**, negociando entre ellos. A
   favor: paralelismo máximo. En contra: nadie responde de nada, los conflictos
   de escritura son inevitables y la trazabilidad se pierde.
2. **Coordinador único con especialistas acotados**, cada uno con alcance,
   herramientas y juez propios. En contra: el coordinador es cuello de botella.
3. **Un solo agente haciéndolo todo.** Simple. En contra: sin separación de
   funciones, el mismo agente es autor, aprobador y desplegador.

## Decisión

Coordinador con especialistas. Git, los jueces y los artefactos son el canal de
comunicación; ningún chat ni memoria de proveedor es fuente de verdad. Regla
central: **un agente no puede ser a la vez autor, aprobador y desplegador.**

## Consecuencias

- Cada tarea necesita identificador, dueño, alcance, juez y artefactos, lo que
  añade ceremonia a tareas pequeñas.
- Los agentes que escriben trabajan en ramas o worktrees separados: nunca dos
  escritores sobre los mismos archivos.
- El coordinador limita el paralelismo. Aceptado a cambio de trazabilidad.

## Evidencia

`docs/MULTI_AGENT_AUTOMATION.md`, topología y reglas de conexión;
`.agents/tasks/*.json`; `tools/phase_start.py`.
