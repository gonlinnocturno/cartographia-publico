# Revisión cruzada externa — campaña técnica de Sol (7.2, 7.3, 5.1, 5.2)

**Revisor:** Opus (Claude Code en la nube, perfil `opus-5-cloud`), 2026-08-07.
**Por qué:** el flujo exige que la otra IA verifique antes de dar una tarea por
cerrada; 7.3, 5.1 y 5.2 estaban "cerradas técnicamente, cruce externo
pendiente". Este documento es ese cruce, **ejecutado** donde el entorno lo
permite (repo, shell, Python, trimesh; sin DCC ni GitHub Actions locales).

Base revisada: `origin/main` = `dd0ecb1`, fusionada en la rama de trabajo con
la auditoría del 26/07. Suite combinada tras el merge: **56 tests OK**.

---

## 7.2 — CI mínima segura · VERIFICADA EN PARTE. Corrección posterior

> **Corrección (2026-08-07, tarde).** El veredicto de abajo era incompleto y lo
> rectifico: verifiqué el **contenido** del workflow, pero no si el ruleset de
> `main` **exige** esos checks — y no declaré ese límite, que es el error real.
> Con una captura del ruleset aportada por el usuario se ve que en "Status checks
> that are required" solo figura **`gate`**: **`security` no es obligatorio**.
>
> Consecuencia concreta: hoy un PR con un secreto filtrado por Gitleaks, una
> dependencia vulnerable en `pip-audit` o un error de Ruff **se puede fusionar**.
> El job se ejecuta y sale en rojo, pero no bloquea. Es justo el riesgo que 7.2
> existía para cerrar, así que 7.2 **no** estaba cerrada del todo.
>
> Remediación: ruleset de `main` → "Require status checks to pass" →
> **+ Add checks → `security`**. **Aplicada por el usuario el mismo día**, así
> que los dos jobs ya bloquean y 7.2 queda cerrada.
>
> Lección de método: un control configurado en un archivo no es un control
> vigente hasta que algo lo exige. Para lo que vive fuera del repo hay que decir
> "no verificado", no "conforme".

Comprobado sobre `.github/workflows/session-check.yml`:

- Permisos mínimos explícitos (`contents: read`, `pull-requests: read`),
  concurrencia con cancelación y `timeout-minutes` en ambos jobs. ✓
- Las 3 actions fijadas a SHA completo con comentario de versión. ✓
- Locks con hashes: `requirements.lock` (720 `--hash=sha256`) y
  `requirements-ci.lock` (227); instalación con `--require-hashes`. ✓
- **Ejecutado aquí:** `ruff check --select E9,F63,F7,F82 src tools tests`
  (misma selección y versión 0.12.7 que la CI) → `All checks passed!`;
  `pip check` → sin conflictos. ✓
- **No ejecutable aquí:** `pip-audit` y Gitleaks corren en la CI de GitHub;
  no los reproduje localmente. Queda declarado, no fingido.

Observación menor: el gate de CI instala `requirements.lock` (compilado para
Python 3.13) mientras `requirements.txt` sigue existiendo para el flujo local —
dos fuentes que habrá que mantener sincronizadas a mano.

## 7.3 — Manifiestos y worktrees · VERIFICADA, 1 observación

- **Ejecutado:** `tools/phase_start.py --queue .agents/tasks/queue.json`
  selecciona `roadmap-5.3` (primera `ready`), emite el plan completo y no crea
  nada sin `--create-worktree`. ✓ Tests: 6/6 del manifiesto en la suite. ✓
- Los 4 manifiestos y la cola validan; `queue.json` declara la política de no
  lanzar proveedores externos, y coincide con lo que el código hace. ✓
- **Observación (media):** `_plan()` resuelve `base_branch` contra el **`main`
  local** sin comprobar frescura frente a `origin/main`. En este clon, con
  `main` local anticuado, reportó `base_commit 2beedbd` (18 commits por detrás)
  y aun así `ready_to_start: true`: el worktree nacería de una base vieja sin
  aviso. Mitigado porque el protocolo de sesión exige `git pull --rebase` antes,
  pero la herramienta no se defiende sola. Sugerencia para el dueño (Sol):
  comparar con `origin/<base_branch>` cuando exista y avisar en el plan.
- Nota menor: `tools/task_manifest.py` no tiene CLI; ejecutarlo directo no hace
  nada y no lo dice. Como es biblioteca + tests, es aceptable, pero un mensaje
  evitaría confusión.

## 5.1 — Backend persistente · VERIFICADA

- Sol's tests (7 store + 2 API) pasan dentro de la suite de 56. ✓
- **Ejercicio propio ejecutado** contra un `JobStore` real en disco:
  - job `running` interrumpido por "reinicio" → `queued` tras
    `recover_inflight()` ✓; `cancelling` interrumpido → `cancelled` ✓;
    cancelación antes de correr → `cancelled` directo ✓.
  - Límite de reintentos: el cuarto intento lanza `InvalidTransition
    ("maximum attempts reached")` ✓.
  - Doble `claim` del mismo job: `True` / `False` ✓.
- **Observaciones (endurecimiento, no defectos en el diseño actual):**
  1. `claim()` hace leer-luego-escribir en transacción diferida; con un único
     proceso orquestador (el diseño actual: FastAPI + un hilo worker) es
     correcto, pero si algún día hay varios procesos, dos pueden reclamar el
     mismo job. Un `UPDATE ... WHERE state IN ('queued','retrying') AND
     cancel_requested=0` con comprobación de `rowcount` lo haría atómico.
  2. `transition()` permite la transición a sí mismo (`state == current`) y
     escribe un evento duplicado cada vez.

## 5.2 — Contratos de workers DCC · DEFECTO REAL ENCONTRADO Y CORREGIDO

Lo bueno primero: contrato de capacidades legible por máquina ✓, timeout que
reporta sin fingir éxito ✓, `returncode` distinto de cero no es excepción ✓,
Unreal no sondea red por defecto ✓.

**Defecto confirmado ejecutando** (no leyendo): `run_isolated_process`
prometía "aislamiento por process group", pero en el timeout llamaba a
`process.kill()`, que solo mata al **hijo directo**:

- Demostración en este entorno: hijo que lanza un nieto durmiente → timeout →
  `status: timeout` correcto, pero **el nieto seguía vivo** (verificado con
  `os.kill(pid, 0)` tras la muerte del hijo).
- En POSIX ni siquiera se creaba grupo propio (`start_new_session` ausente) —
  y la CI de este repo corre en `ubuntu-latest`, o sea, en POSIX.
- En Windows se creaba `CREATE_NEW_PROCESS_GROUP` pero nunca se usaba para
  matar al grupo (`TerminateProcess` solo alcanza ese PID).
- El test de Sol usaba un proceso hoja, así que no podía detectarlo. Un worker
  DCC real (Blender/Houdini) siempre lanza subprocesos: es justo el caso real.

**Corrección aplicada** en `orchestrator/workers/contracts.py`:
`start_new_session=True` en POSIX + `os.killpg` en el timeout; `taskkill /T /F`
en Windows. Semántica de `ProcessResult` intacta; los 4 tests de Sol siguen
verdes y hay regresión nueva (`test_timeout_kills_the_whole_process_tree`) que
reproduce el árbol hijo→nieto y comprueba que el nieto muere.

---

## Veredicto

| Tarea | Cruce externo | Resultado |
|---|---|---|
| 7.2 CI segura | hecho en dos pasos: el cruce inicial no miró el ruleset | conforme **tras corregirlo**: faltaba `security` como check obligatorio; el usuario lo añadió el 2026-08-07 |
| 7.3 manifiestos/worktrees | hecho, ejecutado | conforme, 1 observación media (base local sin frescura) |
| 5.1 backend persistente | hecho, ejecutado | conforme, 2 notas de endurecimiento |
| 5.2 contratos workers | hecho, ejecutado | **1 defecto real corregido** + regresión |

La campaña técnica de Sol es trabajo sólido; el único defecto funcional estaba
donde ningún test miraba (árboles de procesos). Con esta revisión, 7.3, 5.1 y
5.2 cumplen el requisito de verificación por la otra IA. 7.2 también, tras
añadir `security` como check obligatorio el mismo día.

La siguiente tarea de la cola sigue siendo **5.3** (Studio MVP), dueño Sol, con
`ready_to_start` confirmado por el propio launcher de 7.3.

## Verificado del ruleset con la captura del usuario (2026-08-07, tarde)

| Ajuste | Estado | Efecto |
|---|---|---|
| Required approvals | **0** | el nivel 1 se fusiona sin aprobación |
| Require review from Code Owners | **activado** | el nivel 2 sigue exigiendo aprobación humana |
| Require status checks | `gate` + `security` | correcto tras el hallazgo: al leer la captura solo estaba `gate`; el usuario añadió `security` |
| Require branches to be up to date | activado | si `main` avanza, hay que actualizar la rama antes de fusionar |
| Require conversation resolution | activado | un comentario de revisión sin resolver bloquea el auto-merge |
| Block force pushes | activado | correcto |
| Allowed merge methods | Squash, Rebase | compatible con el auto-merge armado en squash |

Esto **cierra la duda que este informe dejaba abierta**: 0 aprobaciones y
CODEOWNERS conviven. Comprobado con este mismo PR, que toca `.claude/`,
`.github/` y `tools/model_behavior.py` y por tanto sigue en `blocked` esperando
aprobación humana — la política por niveles funciona sobre el caso real.
