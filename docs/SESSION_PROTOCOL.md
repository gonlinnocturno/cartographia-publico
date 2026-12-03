# Protocolo de sesión — Cartographia

Regla única e innegociable: **toda sesión abre y cierra con el gate verde.** El
gate es el mismo script para el coordinador, los subagentes y la CI, así ninguno
"se fía" de otro.

```bash
# gate estándar (rápido): git-sync + compile + tests
python tools/session_check.py
# gate + validación de geometría (trimesh sobre las muestras)
python tools/session_check.py --geometry
# gate + smoke test DCC en Blender (lento; solo si Blender está instalado y comprobado)
python tools/session_check.py --dcc
```

Sale con código `0` si VERDE, `1` si ROJO. Sin verde no se trabaja ni se cierra.
En Windows, usa el intérprete del proyecto: `.venv\Scripts\python.exe`.

> **Flujo exclusivamente Claude desde 2026-10-17**
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)). Los prompts de Sol/Codex
> y de Opus en teléfono quedan **sustituidos** y se conservan, sin editar, en
> [PROMPTS_SUSTITUIDOS_2026-10-17.md](PROMPTS_SUSTITUIDOS_2026-10-17.md).

## Disparadores por palabra

`/inicio` y `/cierre` fueron disparadores de Codex; **no son comandos de Claude
Code**. Aquí el equivalente es pedírselo al coordinador en lenguaje natural
("inicia sesión" / "cierra sesión"); él ejecuta el ritual completo sin más
instrucciones, salvo que el gate salga ROJO o haya conflicto de git, en cuyo caso
avisa y para.

## Automatización del gate (además del manual)

- **CI en GitHub Actions** (`.github/workflows/session-check.yml`): se ejecuta
  **sola** en cada push y PR a `main`. Corre `gate` (`session_check --geometry`)
  y `security` (Gitleaks, `pip-audit`, Ruff). Es el juez neutral.
- **Hook local `pre-push`** (`tools/hooks/pre-push`): bloquea el push si el gate
  estándar sale rojo. Se activa **una vez por copia local** con
  `git config core.hooksPath tools/hooks`.

## Ritual de ARRANQUE (coordinador)

1. `git pull --rebase origin main` — parte de lo último.
2. **Comprobar a los demás agentes:** `python tools/agents_check.py` **y** la
   lista de PR abiertos en GitHub (`gh pr list`); la herramienta no ve PR. Una
   rama antigua no es un agente que sigue trabajando; no se borra, esconde ni
   incorpora nada ajeno.
3. Comprobar las herramientas realmente disponibles en la sesión: repo, shell,
   Python del proyecto, Git, GitHub y mecanismo de delegación. DCC solo si la
   tarea lo requiere, y entonces se ejecuta de verdad.
4. `python tools/session_check.py --geometry` — confirma base verde.
   - Si ROJO, **distingue entorno de proyecto** (intérprete equivocado, falta de
     dependencias, herramienta ausente) de un fallo real, y resuelve primero el
     bloqueo correspondiente. No se atribuye automáticamente a la sesión anterior.
5. Lee `docs/ROADMAP.md` (tarea activa) y el último bloque de `docs/TRASPASOS.md`.
6. `python tools/phase_start.py --queue .agents/tasks/queue.json --format json`.
   Si hay una tarea `ready`, prepara su rama/worktree con `--create-worktree`.
   Si el manifiesto está `standby` o `blocked`, o el gate está rojo, informa y para.

## Ritual de CIERRE (coordinador)

1. `python tools/session_check.py --geometry` (más `--dcc` si se tocó un adaptador
   DCC **y** Blender está comprobado). Debe ser VERDE; si no, arréglalo o revierte.
2. Actualiza `CHANGELOG.md` si hubo cambio relevante y `docs/ROADMAP.md` si una
   tarea cambió de estado. **Lo hace el coordinador**, no los escritores.
3. Commit (qué y por qué) + bloque de traspaso en `docs/TRASPASOS.md` (formato de
   `WORKFLOW_IA.md` §5). Sin force-push.
4. Por cada escritor delegado, **antes de integrar su commit**:
   `python tools/guard_writer.py --audit-diff <base>` (sale 1 si el diff toca la
   superficie de permisos/CI/gate; el hook es la primera barrera y esta auditoría no
   depende de que se haya disparado). Después `python tools/agents_check.py` y
   `gh pr list` otra vez antes de abrir el PR.
5. Sube la rama `claude/<id>-<desc>`, abre **un** PR contra `main` y **arma el
   auto-merge en ese PR** (AGENTS.md). `main` no recibe push directo ni bypass.
   Comprueba la fusión efectiva y el estado de `main`; si no fusiona con todo en
   verde, revisa **Rules y Branches** (ADR-0006), nunca quites protecciones.
6. Deja en el traspaso **una sola** tarea siguiente.

## Delegación a subagentes

> **Delegación de escritura suspendida (ADR-0014, observado 2026-10-17).** El hook
> de `tools/guard_writer.py` no se disparó en dos delegaciones reales, y los
> worktrees de los subagentes salen de `origin/main`. Hasta que ROADMAP 7.10
> observe el bloqueo en un escritor real, el coordinador **no delega escritura**:
> solo lectura (`quality-reviewer`, `devsecops-guardian`). Si se levantara la
> suspensión, `--audit-diff` es obligatorio antes de integrar cada commit.

El coordinador delega con el contrato de `WORKFLOW_IA.md` §4. Plantilla mínima
del encargo a un escritor:

```text
Tarea <id> — <objetivo concreto>. Responsable: <perfil>.
Rama <claude/...> en el worktree <ruta>, partiendo del commit <sha>.
Puedes modificar SOLO: <lista>. No toques: <exclusiones>. Salida: <directorio propio>.
Criterios de aceptación: <lista>. Verifica con: <comandos>.
Devuelve: commits (sha), comandos ejecutados con su resultado, limitaciones.
No empujes a main, no abras PR, no fusiones, no despliegues, no borres ramas ni
worktrees, no uses force-push. Sin evidencia ejecutada, no digas "terminado".
```

Reglas:

- Un escritor concurrente = un worktree y un directorio de salida propios; nunca
  dos escritores sobre los mismos archivos.
- Los trabajos DCC que compiten por la misma aplicación se **serializan**.
- Antes de modificar CI/CD, dependencias, permisos de agentes o release, el
  coordinador invoca al `devsecops-guardian`. Si no está disponible, esos cambios
  quedan **bloqueados** y se continúa solo con trabajo independiente.
- Un revisor (`quality-reviewer`) es siempre de solo lectura: relee el diff
  y razona por su cuenta; los jueces (tests, trimesh, Ruff) los ejecuta el
  coordinador o la CI, nunca el revisor.

## Prompt de arranque — coordinador (Claude Code)

```text
Trabajas en el repo Cartographia (main), única fuente de verdad. Eres el
coordinador técnico: conviertes los objetivos del usuario en tareas acotadas,
delegas en subagentes Claude cuando es útil, revisas, integras y verificas.
Los jueces deterministas (gate, tests, trimesh, CI) mandan sobre cualquier
revisión; la fusión la decide la CI (`gate` y `security`).

Arranque: ritual de ARRANQUE de docs/SESSION_PROTOCOL.md.
Decide por tu cuenta lo técnico rutinario. Pregunta al usuario solo ante una
decisión de producto, una acción destructiva, un gasto nuevo o una publicación
no autorizada. No le pidas que transporte mensajes entre agentes.
Cierre: ritual de CIERRE de docs/SESSION_PROTOCOL.md.
```

## Comprobación cruzada

- **Quien implementa → el coordinador reejecuta el juez y otra instancia relee el
  diff** (recalcular el STL con trimesh, correr el juez declarado). Solo si
  coincide, ✅ en el ROADMAP. La
  segunda instancia es otro Claude: es una comprobación adicional, **no** una
  revisión de otro proveedor, y no sustituye al gate.
- **El gate automático es el juez común:** venga el cambio de quien venga, si
  rompe compile/tests/geometría sale ROJO y no se cierra.
- Una sesión sin DCC (nube o PC sin Blender/Houdini/Unreal) puede hacer núcleo y
  `trimesh`, pero **no** validar DCC: lo deja como pendiente y se apoya en los
  informes `docs/VALIDATION_*` ya versionados.

---

## Regla de oro operativa

**Un coordinador activo por vez sobre el repo.** Si dos sesiones trabajan a la
vez, cada una hace `git pull --rebase` antes de commitear y evita tocar los
mismos archivos. El gate + el rebase son la red de seguridad, pero solaparse es
pedir conflictos.
