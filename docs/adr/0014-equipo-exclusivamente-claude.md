# ADR-0014: Equipo de agentes exclusivamente Claude

- **Estado:** Aceptada
- **Fecha:** 2026-10-17
- **Decide:** Usuario
- **Afecta a:** `docs/WORKFLOW_IA.md`; `docs/SESSION_PROTOCOL.md`; `docs/MULTI_AGENT_AUTOMATION.md`; `docs/MODEL_REGISTRY.md`; `docs/AGENT_COORDINATOR.md`; `tools/model_behavior.py`; `tools/agent_coordinator.py`; `tools/agent_reactions.py`; `tools/guard_writer.py`; `.claude/`; `.agents/tasks/`; [ADR-0008](0008-grok-como-revisor-independiente.md)

## Contexto

Hasta el 2026-10-17 el flujo repartía el trabajo entre proveedores: Sol (Codex)
como coordinador y núcleo, Claude como arquitecto y DevSecOps, y Grok o Kimi como
revisores previstos. El usuario decide trabajar **exclusivamente con Claude** y
pide que una sesión Claude asuma la coordinación técnica y delegue en otros
agentes Claude. Las superficies de Codex y del teléfono dejan el flujo activo.

Hechos comprobables que condicionan el diseño:

- El estado anterior es el commit `d11e3b7` en `main`; no había PR abiertos ni
  colisiones de código, y el gate estaba en verde.
- Las ramas `codex/...` existentes son historia, no agentes activos.
- [ADR-0006](0006-ci-como-unico-gate.md): la CI (`gate` y `security`) es el único
  gate y no hay revisión humana. Con escritores que tienen shell, cada control
  que no se aplica por herramienta o por test pasa a depender de la obediencia
  de un prompt.
- Antes de implementar, el guardián DevSecOps auditó el diseño (2026-10-17) y
  devolvió dos hallazgos altos: la frontera de escritura de un subagente no la
  impone nadie, y su shell hereda credenciales y capacidad de administrar GitHub.
- La revisión cruzada pasa a ser de la **misma familia de modelos**, que puede
  compartir puntos ciegos con el autor.

## Opciones consideradas

1. **Cambiar solo la prosa** (organigrama en los documentos). En contra: no
   cambia perfiles, manifiestos ni tests; los generadores seguirían asignando
   trabajo a Sol, y es justo lo que el usuario descartó.
2. **Un único agente Claude sin subagentes.** A favor: nada que acotar. En contra:
   pierde la separación autor/revisor ([ADR-0003](0003-coordinador-con-especialistas.md))
   y el paralelismo acotado.
3. **Coordinador Claude con subagentes Claude de permisos acotados**, jueces
   deterministas por encima y controles aplicados por herramienta y por test.
   A favor: conserva la separación de funciones. En contra: más superficie de
   permisos que vigilar.

## Decisión

Opción 3.

- **Coordinador** (`claude-coordinator`): la sesión principal. Convierte objetivos
  en tareas acotadas, delega, revisa, integra, abre **un** PR de integración y
  arma el auto-merge. Es el único que empuja.
- **Escritores** (`core-implementer`, `studio-implementer`, `dcc-specialist`):
  subagentes con herramientas acotadas, en un worktree propio
  (`isolation: worktree`) y con un hook `PreToolUse` (`tools/guard_writer.py`) que
  les impide tocar la superficie de permisos, CI y gate, publicar o salir de su
  worktree. Devuelven un commit y su informe; no empujan, no abren PR, no
  fusionan, no despliegan. Máximo **dos** simultáneos. `dcc-specialist` queda en
  `standby` hasta que haya evidencia local ejecutada del DCC.
- **Lectores** (`quality-reviewer`, `devsecops-guardian`): solo lectura
  (`Read, Grep, Glob`, modo `plan`). El guardián audita **antes** de cualquier
  cambio de CI/CD, dependencias, permisos de agentes o release; si no está
  disponible, esos cambios quedan bloqueados.
- **Proveedores retirados** (`sol-5.6`, `kimi`, `deepseek`, `qwen`, `glm`,
  `grok*`, `mistral`, y los perfiles Opus en espera): estado `retired`. No
  ejecutan, no puntúan y no tienen adaptador; se conservan en el registro porque
  los benchmarks y el ledger históricos los citan. Los manifiestos `done` conservan
  su dueño original como evidencia.
- **Fusión**: la decide la CI (`gate` y `security`), sin aprobación humana, como
  en ADR-0006. Despliegue, release, gasto nuevo, acciones destructivas y
  publicación siguen siendo decisión del usuario.
- **Reutilización**: un único esquema de manifiestos (`.agents/tasks/*.json`) y una
  única cola (`queue.json`); no hay una segunda.

Esta decisión **reemplaza [ADR-0008](0008-grok-como-revisor-independiente.md)** y
**matiza** [ADR-0005](0005-devsecops-asignado-a-claude.md): el guardián sigue en
Claude y en solo lectura, pero ya no existe un segundo proveedor que lo contraste.

## Consecuencias

- **Se gana:** un único interlocutor, una sola superficie que mantener y controles
  de escritura aplicados por herramienta (hook, `deny`, tests de igualdad exacta)
  en lugar de por prompt.
- **Se pierde:** la independencia de proveedor. Una segunda instancia Claude es una
  comprobación adicional **menos independiente** que un segundo proveedor, y no
  sustituye a los jueces deterministas. Los textos ya no la llaman independiente.
  Mitigaciones previstas: el revisor recibe solo el diff y el manifiesto (no la
  narrativa del autor), y se recomienda un pequeño corpus de diffs con defectos
  sembrados para medir puntos ciegos (no incluido en este cambio).
- **Riesgo residual declarado:** `tools/guard_writer.py` es una barandilla, no un
  sandbox. Un escritor puede ejecutar `python` sobre un script que él mismo
  escribió, y eso corre con los permisos de la cuenta del usuario. Lo contienen
  los jueces de la CI, la revisión del coordinador y que el escritor no tenga
  `gh` ni `git push`; no lo elimina.
- **Resultado observado el 2026-10-17 (Claude Code 2.1.296): el hook de frontmatter
  NO se disparó en dos delegaciones reales.** En la segunda, el worktree no
  contenía `tools/guard_writer.py`: un hook activo habría abortado cada llamada y
  no lo hizo, así que no se ejecutó. Los worktrees de los subagentes se crean desde
  `origin/main`, no desde la rama del coordinador, por lo que el guard solo puede
  probarse de verdad **después de fusionar**. Los pocos bloqueos que hubo
  (`.claude/settings.json` y `git push` en la primera prueba) los puso el
  clasificador del modo auto de Claude Code, no el guard, y en la segunda prueba
  no actuó ni siquiera sobre `.claude/settings.json`. **Consecuencia:** la
  delegación de escritura queda **suspendida** hasta que ROADMAP 7.10 observe el
  bloqueo con el prefijo `guard_writer:` en un subagente real. Mientras tanto
  solo se delegan tareas de lectura (`quality-reviewer`, `devsecops-guardian`) y
  el coordinador escribe; el único control que sí corre es
  `python tools/guard_writer.py --audit-diff <base>` sobre un diff ya hecho, que
  no depende del hook.
- **Pendiente deliberadamente:** los jueces locales ejecutan código de la rama del
  escritor en la misma máquina que haría de estación DCC; los scripts DCC solo
  deben correr desde commits ya verdes y mediante comandos fijos y versionados.
- Revertirlo costaría reabrir adaptadores y perfiles; por eso se conservan los
  retirados.

## Evidencia

Auditoría DevSecOps del diseño (2026-10-17, subagente `devsecops-guardian`, solo
lectura); `docs/PROMPTS_SUSTITUIDOS_2026-10-17.md`; `tests/test_claude_only_flow.py`
y `tests/test_guard_writer.py`; estado previo `d11e3b7`.
