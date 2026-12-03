# Comportamientos generados

Los comportamientos se generan desde `tools/model_behavior.py` usando:

```text
modelo + categoria -> rol + alcance + comandos + prompt
```

No son rasgos psicologicos del modelo. Son contratos operativos para una sesion
de Cartographia.

## Ejemplos

Desde ADR-0014 el equipo es solo Claude. Los perfiles de otros proveedores siguen
en el registro como `retired` y generan siempre `retired_historical`, sin comandos
ni permisos de ejecución.

### `claude-core-implementer` en categoría A

Rol generado: `core_implementer`. Es un subagente escritor: trabaja en su worktree,
no hace `git pull` ni `push`, no toca `CHANGELOG`/`ROADMAP`/`TRASPASOS` y cierra
con `compileall` + `unittest` y un commit cuyo SHA devuelve al coordinador.

```bat
.venv\Scripts\python.exe tools\model_behavior.py --model claude-core-implementer --category A --format markdown
```

### `claude-core-implementer` en categoría B (DCC)

Rol generado: `dcc_design_only_needs_local_verifier`. Sin un DCC comprobado en esta
máquina solo propone el script; ejecutarlo y validar el STL con `trimesh` es del
coordinador o de `claude-dcc-specialist` cuando salga de `standby`.

### `claude-dcc-specialist`

Rol generado: `standby_pending`. No se le asigna trabajo ejecutable hasta que haya
evidencia local ejecutada de Blender/Houdini/Unreal.

### `claude-quality-reviewer` y `claude-devsecops`

Roles `readonly_reviewer` y `devsecops_guardian_readonly`. Solo `Read`, `Grep` y
`Glob`: releen el diff y razonan, pero no ejecutan nada. Los jueces los ejecuta el
coordinador o la CI.

```bat
.venv\Scripts\python.exe tools\model_behavior.py --model claude-devsecops --category I --format markdown
```

### Perfiles retirados (`sol-5.6`, `opus-4.8`, `opus-5-cloud`, `deepseek`...)

Rol generado: `retired_historical`. Se conservan para que el ledger y los
benchmarks históricos sigan siendo legibles; no reciben trabajo.

```bat
.venv\Scripts\python.exe tools\model_behavior.py --model sol-5.6 --category B --format markdown
```

### `opus-5-phone`

Rol generado en DCC: `dcc_concept_only_needs_local_verifier`. Asesoría sin repo:
no puede cerrar repo, DCC, `trimesh` ni tests; todo pasa por el coordinador.

## Comportamientos canonicos

| Rol | Puede cerrar tarea | Uso |
|---|---:|---|
| `core_implementer` | si | cambios en `src/`, `tools/`, `tests` con gate |
| `dcc_builder_verifier` | si | scripts DCC, assets generados y juez geometrico |
| `auditor` | si | informe de defectos confirmables |
| `architect` | si, con revision del coordinador y los jueces | decisiones cruzadas de pipeline |
| `speed_runner` | si | tarea acotada con cronometro y gate verde |
| `context_reader` | si | lectura de estado y siguiente accion exacta |
| `asset_pipeline_runner` | si | masters, validacion, renders y comparacion |
| `cost_privacy_assessor` | si | memo de coste/riesgo/localidad |
| `devsecops_guardian` | si, sin auto-merge/deploy | CI/CD, supply chain, secretos y permisos |
| `devsecops_guardian_readonly` | no: sin shell por diseno | rol de `claude-devsecops`, el auditor asignado; emite hallazgos y los jueces los corre el coordinador o la CI |
| `readonly_reviewer` | no: sin shell por diseno | `claude-quality-reviewer`; revisa el diff con comprobaciones propias, sin sustituir a los jueces |
| `retired_historical` | no | perfil retirado del flujo activo (ADR-0014); solo conserva historia y benchmarks |
| `readonly_auditor` | no: sin shell por diseno | el auditor asignado fuera de la categoria I |
| `draft_only_needs_local_verifier` | no | patch o propuesta que requiere ejecucion local |
| `dcc_design_only_needs_local_verifier` | no | diseno/script DCC que requiere Houdini/Blender/UE real |
| `review_only` | no, salvo categoria documental | segunda opinion |
| `offline_pending` | no | modelo temporalmente no disponible |
| `planned_desktop_integrator_pending` | no | perfil de escritorio pendiente de comprobar localmente |
| `phone_architect_review_only` | no | arquitectura/revision desde telefono, sin repo |
| `phone_review_only_needs_local_verifier` | no | propuesta movil que requiere ejecucion local |
| `dcc_concept_only_needs_local_verifier` | no | diseno DCC sin Houdini/Blender/UE real |

## Regla de cierre

Un comportamiento solo puede cerrar una tarea si `can_execute=true` o si la
categoria no requiere ejecucion y los jueces deterministas la aceptan. En los demas casos,
la salida se registra como pendiente de verificacion local.
