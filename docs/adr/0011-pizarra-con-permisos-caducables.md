# ADR-0011: Pizarra con permisos caducables y compensaciones declaradas

- **Estado:** Aceptada
- **Fecha:** 2026-08-08
- **Decide:** Usuario
- **Afecta a:** `.agents/`; `tools/task_claim.py`; `tools/agent_compensate.py`

## Contexto

Se exploraron ocho patrones de arquitectura multiagente —orquestador-trabajador,
blackboard, jerárquico, swarm, árboles de supervisión, saga, ejecución duradera
y DAG— para decidir cuál encaja mejor.

El hallazgo fue que el proyecto **ya corre un híbrido blackboard +
orquestador-trabajador**, y que dos de esos patrones ya están implementados sin
nombrarlos: `orchestrator/store.py` con SQLite/WAL, estados y
`recover_inflight()` es un motor primitivo de ejecución duradera, y los
contratos de workers de 5.2 son un supervisor rudimentario.

Y otro dato decidió el enfoque: **los agentes no pueden hablar entre ellos**.
Sol vive en Codex, Claude en la nube, Grok headless. Git es el único medio
compartido, así que el blackboard no es una elección de diseño: es lo único
posible.

Los huecos reales no eran de topología:

1. `queue.json` no dice **quién tiene tomada una tarea ni desde cuándo**.
2. Un agente que falla a medias deja rastro que nadie limpia: rama huérfana, PR
   roto, worktree colgado.
3. La supervisión existe para trabajos DCC, no para tareas de agente.

## Opciones consideradas

1. **Rediseñar a orquestador puro.** Más control y trazabilidad. En contra: no
   resuelve ninguno de los tres huecos, añade cuello de botella, y la
   bibliografía da ~285 % de sobrecoste de tokens en versiones centralizadas
   frente a ~58 % en las independientes.
2. **Swarm de pares.** Descartado: rompería la separación autor/auditor que
   exige el modelo de seguridad.
3. **Mantener el híbrido y cerrar los tres huecos.**
4. **Solo documentar** y dejar los huecos para 7.4.

## Decisión

Opción 3, con un hallazgo de diseño: **los huecos 1 y 3 son el mismo
mecanismo**. Un permiso con caducidad evita colisiones *y* detecta al agente
caído — es la semántica `one_for_one` de Erlang/OTP aplicada a tareas.

Se eligió **permiso caducable, no candado**: un candado que no caduca convierte
cualquier agente caído en un bloqueo eterno que solo un humano puede resolver.

El hueco 2 se cubre con un **detector**, no con un ejecutor: cada hallazgo trae
su comando de compensación para que lo revise una persona. Borrar ramas o
worktrees por iniciativa propia es justo lo que un agente no debe hacer solo —
si el detector se equivoca, la compensación destruye trabajo real.

## Consecuencias

- Un agente debe tomar la tarea antes de empezar y renovar si tarda más del TTL.
  Es ceremonia añadida, y es el precio de que dos no colisionen.
- El TTL por defecto son tres horas: una sesión larga sin renovar. Demasiado
  corto interrumpe trabajo real; demasiado largo tarda en liberar una tarea
  abandonada.
- Los permisos no se versionan: son estado efímero. Si algún día hace falta
  exclusión entre máquinas, se versionan y git arbitra la carrera.
- El detector no ejecuta nada, así que un efecto lateral huérfano sigue
  requiriendo una decisión humana. Deliberado.
- **Defecto propio, encontrado ejecutando:** la primera versión del detector
  proponía borrar *la rama actual*, porque una rama recién creada no tiene
  commits propios y git la da por fusionada. Corregido y con test de regresión.

## Evidencia

`tests/test_task_claim.py` (16 tests); prueba de humo del ciclo completo:
tomar → estado → intento de robo rechazado → liberar.
