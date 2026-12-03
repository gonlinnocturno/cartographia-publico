# Arquitectura multiagente y DevSecOps

## Decisión

Cartographia usará un **coordinador con especialistas**, no una red de agentes
con permisos equivalentes. Git, los jueces y los artefactos son el canal de
comunicación; ningún chat ni memoria de proveedor es fuente de verdad.

> **Actualización 2026-10-17 — equipo exclusivamente Claude
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)).** La topología
> (coordinador con especialistas) no cambia; cambian los ocupantes. Una sesión de
> Claude Code es el **coordinador técnico**; los especialistas son subagentes
> Claude con perfiles propios en `.claude/agents/` (`core-implementer`,
> `dcc-specialist`, `studio-implementer`, `quality-reviewer`) más el
> `devsecops-guardian`. Codex/Sol, Grok, Kimi y los demás proveedores salen del
> flujo activo y pasan a `retired` en el registro, **conservando** sus resultados
> históricos. Los apartados que siguen describen la arquitectura; donde nombran a
> un proveedor retirado, es historia (ver el estado `retired` en
> `docs/MODEL_REGISTRY.md`).

El coordinador Claude conserva **coordinación operativa, integración y
verificación**; los escritores implementan tareas acotadas en su propio worktree.
Ningún agente aprueba su propio cambio de riesgo alto: lo cubren el guardián
DevSecOps (solo lectura), una relectura por otro revisor Claude (misma familia) y, sobre todo, los
jueces deterministas de la CI.

El `devsecops-guardian` es un especialista de solo lectura. Su función es revisar
CI/CD, permisos, dependencias, secretos, trazabilidad y superficie de ataque; no
despliega ni fusiona cambios.

### Titular del rol: Claude (asignado 2026-08-07)

Decisión del usuario tras comparar Claude frente a Grok para el puesto. Queda
registrado como `claude-devsecops` en `docs/MODEL_REGISTRY.md`, en el generador
`tools/model_behavior.py` y en `standing_roles` de `.agents/tasks/queue.json`.

Base de la decisión, con los criterios que este repo ya tenía:

- **Evidencia medida:** verificación/auditoría (categoría C) es la única
  categoría con ventaja registrada para Claude en el ledger (n≈3). Las dos
  últimas pasadas la reforzaron: 5 defectos reales en `model_behavior.py` sobre
  código con tests verdes (`docs/AUDIT_SOL_2026-07-26.md`) y el fallo del árbol
  de procesos en 5.2 (`docs/CROSS_REVIEW_2026-08-07.md`). `grok` no tiene
  ninguna fila en el ledger, así que asignarle un rol de confianza alta
  contradiría el método de este proyecto.
- **Confinamiento real:** la superficie ya existe y está limitada de forma
  nativa (`Read, Grep, Glob`, sin `Bash` ni escritura, `permissionMode: plan`).
  Un tercer proveedor exigiría un wrapper con credenciales propias, es decir más
  superficie de ataque justo en el rol que audita superficie de ataque.
- **Privacidad:** el rol toca workflows, permisos y manejo de secretos. La regla
  de privacidad del registro desaconseja enviar eso a una API cloud cerrada.

**Qué significa "autónomo" aquí, y qué no.** Autónomo es que arranca por su
cuenta, sin esperar a que otro modelo lo invoque, y que emite la auditoría
completa. No es autonomía de escritura: sigue sin `Bash`, sin `Write/Edit`, sin
fusionar y sin desplegar. Ampliar esos permisos sería relajar un control — justo
lo que el propio guardián tiene prohibido recomendar — y rompería la regla 5 de
más abajo (nadie es autor, aprobador y desplegador a la vez).

**Separación de funciones.** Cuando la sesión coordinadora es también Claude,
autor y auditor comparten familia de modelo. Mitigación vigente: el guardián
corre como subagente aislado y de solo lectura; los jueces deterministas los
ejecuta el coordinador o la CI neutral; y la fusión depende **solo** de la CI
(`gate` y `security`, ADR-0006). Que haya un segundo par de ojos humano **no** es
una mitigación vigente: la decisión de 2026-08-07 la retiró y los tests de
invariantes la sustituyen. Desde ADR-0014 tampoco existe un segundo proveedor; si
algún día se registra uno con superficie real, se abre un duelo de categoría I y
el ledger decide si el rol cambia de manos.

## Topología objetivo

```text
Usuario (objetivos y decisiones de producto)
  |
  +-- Coordinador activo (una sesión principal de Claude Code)
      |
      +-- core-implementer           -> rama/worktree propio
      +-- studio-implementer         -> rama/worktree propio
      +-- dcc-specialist             -> máquina local confiable
      +-- geometry verifier          -> jueces deterministas
      +-- devsecops-guardian         -> auditoría sin escritura
      +-- quality-reviewer           -> otra instancia Claude, solo lectura
              |
              +-- PR + artefactos + métricas + traspaso
                       |
                       +-- CI neutral (gate + security) -> auto-merge -> main
                                                  release: autorización explícita del usuario
```

## Reglas de conexión

1. Una tarea tiene identificador, dueño, alcance de archivos, juez y artefactos.
2. Los agentes que escriben trabajan en ramas o worktrees separados. Nunca dos
   escritores sobre el mismo árbol y los mismos archivos.
3. Los especialistas devuelven salidas estructuradas; el coordinador no copia
   conversaciones completas entre proveedores.
4. Toda salida ejecutable pasa por un juez determinista. Una revisión de otro
   modelo complementa el gate, no lo sustituye.
5. Un agente no puede hacer a la vez de autor, aprobador y desplegador.
6. Las credenciales se inyectan en tiempo de ejecución y nunca se incluyen en
   prompts, trazas, informes o archivos del repositorio.
7. Los workers DCC solo procesan commits o artefactos confiables. No ejecutan
   código de PR externas en el PC que contiene licencias, claves o masters.

## Contrato de la pizarra: permisos caducables (2026-08-08)

La topología real de este proyecto es un **híbrido blackboard +
orquestador-trabajador**: git y `.agents/tasks/queue.json` son la pizarra. No es
una elección estética — los agentes viven en superficies distintas y **no pueden
hablar entre ellos**, así que git es el único medio compartido.

Faltaba el contrato: quién tiene tomada una tarea y desde cuándo.

```bash
python tools/task_claim.py --task roadmap-5.3 --agent claude-core-implementer --acquire
python tools/task_claim.py --task roadmap-5.3 --agent claude-core-implementer --renew
python tools/task_claim.py --task roadmap-5.3 --agent claude-core-implementer --release
python tools/task_claim.py --reap     # libera los caducados
python tools/task_claim.py --status
```

**Permiso, no candado.** Caduca a las tres horas si nadie renueva, así que el
mismo mecanismo que evita colisiones **detecta al agente caído**: un permiso
caducado significa que alguien empezó y no volvió, y `--reap` devuelve la tarea
a la cola sin intervención humana. Es `one_for_one` de Erlang/OTP —reiniciar
solo lo que falló— aplicado a tareas de agente.

## Compensaciones: qué deshace cada efecto lateral

```bash
python tools/agent_compensate.py
```

| Efecto lateral | Compensación |
|---|---|
| Trabajo del orquestador a medias | `JobStore.recover_inflight()` (automática) |
| Permiso sin renovar | `tools/task_claim.py --reap` |
| Worktree registrado sin directorio | `git worktree prune` |
| Rama ya fusionada | `git branch -d <rama>` |
| Rama estancada sin fusionar | revisar `git log main..<rama>` antes de tocar |

**Detecta, no ejecuta.** Cada hallazgo trae su comando; ninguno se aplica solo.
Borrar ramas o worktrees por iniciativa propia es justo lo que un agente no debe
hacer sin que lo mire una persona.

## Manifiestos y arranque automático seguro (7.3)

Cada tarea activa tiene un JSON en `.agents/tasks/` con identificador, fase,
dueño, rama base, rama de trabajo, worktree, alcance, jueces, artefactos y
estado. `tools/task_manifest.py` lo valida sin dependencias externas. El
arranque se inspecciona desde el checkout principal (no desde el worktree ya
creado) con:

```text
python tools/phase_start.py --queue .agents/tasks/queue.json --format json
```

Cuando el plan devuelve `ready_to_start=true`, el coordinador puede crear el
aislamiento explícitamente:

```text
python tools/phase_start.py --queue .agents/tasks/queue.json --create-worktree
```

El launcher nunca inicia un proveedor. Solo crea la rama y el worktree
declarados; los subagentes los lanza el coordinador desde su sesión, con el
contrato de delegación de `docs/WORKFLOW_IA.md` §4. Así se elimina la espera por
una confirmación conversacional sin convertir la automatización en ejecución no
auditada.

## Superficies y automatización

### Claude Code local (única superficie activa)

- El coordinador es la sesión principal. Delega en los subagentes de proyecto de
  `.claude/agents/`: tres escritores acotados (`core-implementer`,
  `dcc-specialist`, `studio-implementer`) y dos de solo lectura
  (`quality-reviewer`, `devsecops-guardian`).
- **Un escritor concurrente = un worktree y un directorio de salida propios.**
  Los trabajos DCC se serializan si compiten por la misma aplicación.
- Los escritores no empujan a `main`, no abren el PR de integración, no fusionan,
  no despliegan y no borran ramas ni worktrees; eso lo centraliza el coordinador.
  `tests/test_claude_only_flow.py` convierte esas condiciones en comprobaciones.
- Los equipos de agentes se reservan para trabajo realmente paralelo con
  archivos disjuntos. Mientras sean experimentales, no son requisito del flujo.
- Los hooks implementan reglas deterministas de inicio, validación y bloqueo;
  no deben ocultar un fallo con `true` o un código de salida ignorado.

### Superficies retiradas del flujo activo (ADR-0014)

Codex local/escritorio, Grok, Kimi, DeepSeek, Qwen, GLM, Mistral y cualquier API
u open-weight quedan `retired`. No hay adaptador activo para ellos en
`tools/agent_coordinator.py`. Se conservan sus resultados, benchmarks y la
documentación de por qué se evaluaron. Si algún día se readmite uno, es una
decisión de producto nueva (ADR nuevo), con superficie real registrada, privacidad
revisada (nada de masters ni secretos a una API externa) y benchmark previo.

## Pipeline CI/CD y DevSecOps objetivo

### PR rápida

- Compilación y tests.
- `session_check.py --geometry`.
- Validación de formato del diff y archivos generados.
- Análisis estático y auditoría de dependencias.
- Revisión de secretos y permisos de workflows.

### CI pesada

- Corpus dorado de las 12 categorías.
- Métricas de tiempo y memoria.
- Comparación de artefactos y reportes reproducibles.
- CodeQL/SARIF cuando la licencia del repositorio lo permita.

### DCC confiable

- Runner local separado y manual (`workflow_dispatch` o etiqueta aprobada).
- Solo commits internos revisados; nunca código no confiable de forks.
- Blender/Houdini/Unreal sin credenciales innecesarias y con directorios de
  salida aislados.

### Entrega

- Artefactos versionados y con hash/procedencia.
- Entorno GitHub protegido para **release**: publicar o firmar exige autorización
  explícita del usuario, que no se deduce de que el PR haya fusionado. (La
  fusión a `main` no pide aprobación humana: la decide la CI, ADR-0006.)
- Credenciales de publicación de corta duración/OIDC cuando exista despliegue.
- Firma/atestación del instalador cuando Cartographia Studio se distribuya.

## Brechas actuales observadas

- La fase 7.2 ya cerró las brechas de CI mínima: el workflow de sesión incluye un
  job de seguridad con permisos mínimos, acciones fijadas a SHA, locks con hashes,
  `pip-audit`, Ruff y Gitleaks. La evidencia reproducible está en
  `docs/CI_SECURITY.md`.
- El hook `SessionStart` de Claude termina con `true`: informa del gate, pero no
  bloquea una sesión roja.
- El repositorio local no demuestra que branch protection, CodeQL, Dependabot o
  secret scanning estén habilitados en GitHub; debe comprobarse en remoto.

CodeQL, Dependabot y la configuración remota de secret scanning siguen fuera del
alcance de 7.2 y quedan para una auditoría de la configuración de GitHub. Gitleaks
sí queda ejecutándose en CI para cada push a `main` y pull request dirigido a `main`.

## Política de fusión: la CI es el único gate (2026-08-07)

Decisión del usuario. Un PR se fusiona **solo** cuando pasan `gate` y
`security`; no hace falta ninguna aprobación de revisión. Con auto-merge armado,
la fusión es automática.

### Por qué se llegó aquí

El planteamiento inicial fue de dos niveles, con las rutas sensibles exigiendo
aprobación humana vía CODEOWNERS. Se descartó al comprobar que **no era
aplicable**: GitHub deshabilita "Approve" en tus propios PR, y en este repo
todos —los de Sol y los de Claude— se crean con la cuenta `gonlinnocturno`. El
requisito no añadía revisión: solo obligaba a un bypass de administrador en cada
cambio sensible.

Queda dicho con precisión para el registro: Claude recomendó **conservar** el
requisito para las rutas sensibles; el usuario decidió lo contrario tras conocer
el análisis. La decisión es del usuario y esta sección la implementa.

### Qué se pierde

Nadie ve necesariamente el diff antes de que entre. Un cambio en
`.claude/agents/`, `.github/`, los locks o los contratos `AGENTS.md`/`CLAUDE.md`
puede fusionarse sin lectura humana previa. **No hay forma de recuperar esa
lectura con automatización**: la revisión humana es humana. Lo que sí se puede
—y se ha hecho— es convertir en fallo de CI cada degradación concreta que
preocupaba.

### Qué lo compensa (todo dentro del gate, así que bloquea de verdad)

| Riesgo | Control que lo convierte en CI roja |
|---|---|
| Dar escritura, `Bash` o fusión al auditor DevSecOps | `tests/test_devsecops_assignment.py` lee el frontmatter del subagente y exige `Read, Grep, Glob` + `permissionMode: plan` |
| Quitar el job `security`, desfijar una action de su SHA, poner permisos de escritura, dejar de usar `--require-hashes` | `tests/test_ci_workflow_integrity.py` |
| Renombrar o borrar un job obligatorio | el check exigido nunca reporta y el PR queda bloqueado: se protege solo |
| Borrar el deny-list de lectura de secretos o las reglas de `.gitignore` | `tests/test_devsecops_assignment.py::SecretDenyListTests` |
| Secreto filtrado, dependencia vulnerable, error estático | job `security`: Gitleaks, `pip-audit --strict`, Ruff — **obligatorio desde 2026-08-07** |
| Reescritura de historia | "Block force pushes" |
| Fusionar sobre una base obsoleta | "Require branches to be up to date" |
| Fusionar con una objeción de revisión abierta | "Require conversation resolution" |

Regla de mantenimiento que se deriva de esto: **al añadir un control de
seguridad, añade su test en el mismo cambio.** Un control sin test ya no lo
protege nadie; antes lo cubría la revisión obligatoria y ahora no existe.

### CODEOWNERS sigue, pero como declaración

`.github/CODEOWNERS` deja de bloquear. Se conserva porque declara quién responde
de cada ruta y porque GitHub le pide revisión automáticamente, lo que da aviso
sin frenar. `tests/test_devsecops_assignment.py` mantiene la correspondencia
entre esa lista y las rutas sensibles para que el archivo no se quede obsoleto.

### Configuración en GitHub (fuera del repo)

Ruleset de `main` (Settings → **Rules**):

1. **Require status checks to pass** con **`gate`** y **`security`** — los dos.
   Que un job exista en el workflow no lo convierte en gate: si no está en esta
   lista, se ejecuta y no bloquea nada (fue el hallazgo del 2026-08-07).
2. **Required approvals: 0**.
3. **"Require review from Code Owners": desactivado.**
4. Se conservan "Block force pushes", "Require branches to be up to date" y
   "Require conversation resolution".
5. Settings → General → Pull Requests → **Allow auto-merge** activado.

### Trampa comprobada: dos sistemas de protección a la vez

GitHub tiene **dos mecanismos independientes y acumulativos** sobre una rama:

- **Rulesets** — Settings → **Rules**. El sistema actual.
- **Branch protection rules** — Settings → **Branches**. El sistema heredado.

Un merge debe satisfacer **los dos**. El 2026-08-07 esto costó una sesión de
diagnóstico: el ruleset ya tenía "Required approvals: 0" y CODEOWNERS
desactivado, pero la API seguía rechazando la fusión con *"At least 1 approving
review is required by reviewers with write access."* El requisito venía de una
regla **clásica** en Settings → Branches que nadie estaba mirando, porque no
aparece en la pantalla de Rules.

**Síntoma que lo delata:** el PR queda en `mergeable_state: blocked` con todos
los checks obligatorios en verde, sin reviews, sin hilos sin resolver y con la
base al día. Si todo eso está limpio y sigue bloqueado, el requisito viene del
otro sistema.

**Recomendación:** dejar **un solo** mecanismo. Borrar la regla clásica de
`main` en Settings → Branches y conservar solo el ruleset, tras comprobar que
este último mantiene `gate` + `security` obligatorios, block force pushes y
ramas al día. Mientras coexistan, cualquier ajuste del ruleset puede quedar
anulado en silencio por la regla clásica.

**Ninguna de estas dos configuraciones es visible desde el repositorio ni desde
la API con los permisos de la sesión**, así que no se puede verificar con un
test: hay que mirarla a mano cuando algo no fusione.

### El auto-merge se arma por PR, no por repositorio

"Allow auto-merge" solo **habilita la función**. En cada PR hay que activarla,
con el botón "Enable auto-merge" o por API (`enable_pr_auto_merge`). Si no se
arma, un PR con la CI verde se queda esperando un clic indefinidamente. El
coordinador debe armarlo al abrir el PR, en el mismo paso.

### Cuando llegue 7.4

Con una cuenta máquina o GitHub App distinta del autor, la revisión de rutas
sensibles vuelve a ser posible de verdad y conviene reabrir esta decisión: sería
la primera vez que un segundo par de ojos es técnicamente viable en este repo.

## Controles añadidos por la auditoría de la propia asignación (2026-08-07)

El guardián auditó su propio nombramiento y señaló huecos preexistentes. Los
cerrados en el mismo cambio:

1. **`.github/CODEOWNERS`** (no existía): declara quién responde de `.github/`,
   `.claude/`, `.agents/`, `tools/model_behavior.py`, los locks y los contratos
   `AGENTS.md`/`CLAUDE.md`. Se creó para exigir revisión en esas rutas, pero por
   decisión posterior del usuario **ya no bloquea** (ver la política de fusión
   más arriba): queda como declaración y aviso automático. El riesgo que iba a
   cubrir —un PR que le añade `Bash` al propio auditor— lo cubre ahora
   `tests/test_devsecops_assignment.py`, que corre dentro del gate.
2. **`permissions.deny` en `.claude/settings.json`**: el único control contra
   filtrar secretos era una instrucción de "no imprimas el valor", es decir
   comportamiento, no acceso. Ahora la lectura de `.env*`, `secrets/**`,
   `*.pem`, `*.key`, `*.p12`, `*.pfx` e `id_rsa*` está denegada a nivel de
   herramienta. **Verificado ejecutando**: con un `.env` señuelo, el intento de
   lectura devolvió "File is in a directory that is denied by your permission
   settings", y una orden de shell que lo referenciaba también quedó denegada.
3. **Reglas de secretos en `.gitignore`** (no había ninguna, y el proyecto usa
   `MESHY_API_KEY`): nada impedía comprometer un `.env`. Gitleaks en CI lo
   detecta, pero eso ya es tarde. Verificado con `git check-ignore`.

Sigue **pendiente y declarado, no resuelto**: CodeQL, Dependabot y la
configuración remota de secret scanning. El `deny` cubre la herramienta de lectura,
no todo lo que un shell podría hacer, así que la regla de comportamiento del
prompt sigue siendo la segunda capa.

## Implantación por fases

1. **Roles y auditor:** registrar Opus escritorio, categoría I y subagente
   `devsecops-guardian` de solo lectura.
2. **CI mínima segura:** permisos explícitos, dependencias reproducibles,
   `pip-audit`, análisis estático y escaneo de secretos disponibles para repo
   privado.
3. **Aislamiento:** una rama/worktree por escritor y manifiesto de tarea
   máquina-legible con alcance y juez.
4. **Plataforma:** adaptar `orchestrator/` para trabajos persistentes, estados,
   cancelación, reintentos, aislamiento DCC y tests antes de automatizar agentes.
5. **Studio técnico:** editor de recetas, cola/historial, visor, métricas y
   paquete Windows de desarrollo usando fixtures, sin decisiones artísticas.
6. **Coordinador:** trazas redactadas, aprobaciones y proveedores
   intercambiables sobre una plataforma ya estable.
7. **Release:** simular empaquetado, SBOM y procedencia. Firmar o publicar solo
   cuando exista versión distribuible, certificado y autorización explícita del usuario.

La campaña técnica puede completarse sin assets artísticos. Quedan aplazados
los pesos artísticos finales, la calibración por impresión y el aspecto visual
definitivo de Studio.

## Criterio para automatizar un agente nuevo

Se habilita cuando tiene una tarea repetible, entradas mínimas, permisos
limitados, juez objetivo, presupuesto/timeout y salida auditable. Si falta uno de
estos elementos, se mantiene como asesor manual.
