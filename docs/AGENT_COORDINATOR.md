# Agent Control Plane

`tools/agent_coordinator.py` es el punto de entrada común para ejecutar tareas
de agentes en worktrees aislados y recoger evidencia reproducible. Su objetivo
es eliminar el pegado manual de prompts sin convertir a ningún modelo en
administrador del repositorio.

> **Equipo exclusivamente Claude desde 2026-10-17**
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)). El único adaptador
> registrado es `claude-code-opus`, y es de **solo lectura**. El adaptador de Grok
> Build CLI se retiró; su historia queda en `docs/MODEL_REGISTRY.md`. Los
> escritores no se lanzan desde aquí: son subagentes de `.claude/agents/` que
> invoca la sesión coordinadora, con el guard `tools/guard_writer.py`.

## Flujo

```mermaid
flowchart LR
    M[Manifiesto de tarea] --> W[Worktree aislado]
    W --> P[Prompt de model_behavior]
    P --> A[Revisor Claude de solo lectura opcional]
    A --> S[Comprobación de alcance]
    S --> J[Jueces del manifiesto]
    J --> O[report.json + summary.md]
    O --> H[Coordinador revisa -> un PR -> CI gate + security -> auto-merge]
```

## Uso seguro

Desde la raíz del worktree del coordinador:

```powershell
.venv\Scripts\python.exe tools/agent_coordinator.py `
  --manifest .agents/tasks/roadmap-5.3.json
```

Ese modo prepara el informe y ejecuta los jueces, pero no lanza ningún agente.
Para crear el worktree declarado si todavía no existe:

```powershell
.venv\Scripts\python.exe tools/agent_coordinator.py `
  --manifest .agents/tasks/roadmap-5.3.json --create-worktree
```

La ejecución de un agente exige una bandera explícita y un adaptador conocido.
Con Claude Code, cuando el ejecutable `claude` esté instalado y autenticado
localmente, se puede lanzar únicamente el revisor de solo lectura:

```powershell
.venv\Scripts\python.exe tools/agent_coordinator.py `
  --manifest .agents/tasks/roadmap-5.3.json --allow-agent `
  --model claude-quality-reviewer --category D --reviewer-provider claude-code-opus `
  --poll-interval 2
```

El adaptador Claude se ejecuta con `--permission-mode plan`, la lista de
herramientas `Read,Grep,Glob`, la denegación de `Bash,Edit,Write,NotebookEdit` y
`--setting-sources user`: no carga los hooks ni los permisos de proyecto de la
rama que revisa, porque esa rama es justo lo que se está examinando. Si una
plantilla pierde cualquiera de esos controles, el lanzamiento de solo lectura se
rechaza (`tests/test_agent_coordinator.py`). Los logs pasan por redacción de
secretos y el proceso recibe un entorno sin variables cuyo nombre contiene `KEY`,
`TOKEN`, `SECRET` o `PASSWORD`; no se "arregla" una falta de autenticación pasando
una clave. Los informes conservan los argumentos operativos, pero sustituyen el
prompt por `<PROMPT_REDACTED>`.

Cada ejecución crea `build/agent_runs/<run-id>/` con `prompt.md`, logs,
`report.json` y `summary.md`. El coordinador nunca hace commit, push, merge,
deploy ni ejecuta DCC sensible automáticamente. Lo que dice un revisor es una
fuente de hallazgos que el coordinador verifica con los jueces deterministas; la
fusión la decide la CI (`gate` y `security`, [ADR-0006](adr/0006-ci-como-unico-gate.md)),
no la herramienta ni el revisor. Se puede ejecutar únicamente el revisor con
`--allow-agent --reviewer-provider <adaptador>`, sin lanzar un escritor.

## Detección cruzada de agentes

Antes de ejecutar toma un snapshot de todos los worktrees Git registrados y
al terminar compara rama y rutas con estado modificado. Durante Claude Code o un
revisor headless, el monitor vuelve a tomar snapshots cada dos segundos.
El resultado aparece en el campo worktree_monitor de report.json y en la
sección Observed worktree changes de summary.md. El snapshot incluye el SHA de
`HEAD`; si un agente hace commit y deja el worktree limpio, se calculan y enrutan
las rutas de ese intervalo. No se leen contenidos de
otros agentes; solo metadatos de Git y rutas modificadas.

Durante la ejecución se crea `worktree_state.json` dentro del directorio de la
ejecución. El snapshot inicial se incluye en el prompt del agente y el archivo se
actualiza en cada intervalo. Esto permite a otra instancia consultar cambios de
un worktree vecino sin copiar contenido entre worktrees. Con `--poll-interval 0`
se mantienen snapshots inicial/final pero no hay actualización viva.

## Reacciones por rol

La detección activa una **cola de reacciones**, no una orden ciega. Cada ruta
observada se clasifica como `core`, `dcc`, `architecture` o `security` y se
cruza con el rol registrado del agente. Por ejemplo, un cambio en `.github/` o
`.claude/` genera una revisión de impacto para el revisor, una petición de pausa
para el escritor y una tarea de jueces para `devsecops-guardian`.

Cada reacción incluye `agent`, `role`, `changed_paths`, `domains`, `action`,
`mode`, `requires_coordinator_review` y `blocked_actions`. Se guarda en los
eventos, en `worktree_state.json`, en `report.json` y en `summary.md`. Los roles
`architect` y `reviewer` son de solo lectura; **toda reacción la revisa el
coordinador antes de aplicarla**. Como el equipo es de una sola familia, esa
revisión es una comprobación interna y no una aprobación humana: la barrera
efectiva siguen siendo los jueces y la CI.

`blocked_actions` (`merge`, `push_main`, `deploy`, `execute_untrusted_dcc`) dice
qué **no** puede hacer una reacción. No significa que nadie fusione: la
integración ocurre por el PR único que arma el coordinador y que decide la CI. El
coordinador no despierta sesiones interactivas ni ejecuta automáticamente
merge, push a `main`, deploy o DCC no confiable.

## Extensión

Para añadir otro agente, registrar primero su superficie en
`docs/MODEL_REGISTRY.md`, escribir un ADR (hoy el equipo es solo Claude), implementar
un adaptador con lista de argumentos fija, prohibir shell, añadir pruebas y
ejecutar el benchmark general antes de darle permisos de escritura. Los jueces y
el alcance siempre los decide el manifiesto, no el proveedor.
