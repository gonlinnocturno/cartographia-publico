# Registro de modelos agentes

Este registro describe modelos y superficies que pueden participar en benchmarks
de Cartographia. Es editable: antes de una compra, cambio de proveedor o uso de
datos sensibles, revisar la documentacion actual del proveedor.

> **Desde 2026-10-17 el flujo activo es exclusivamente Claude**
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)). Los perfiles de otros
> proveedores pasan a `retired`: no pueden ejecutar ni puntuar en un duelo nuevo,
> pero **se conservan** porque los benchmarks y el ledger históricos los citan.
> Los identificadores de perfil Claude son de **rol**, no de versión de modelo:
> el modelo concreto lo da la superficie (Claude Code) y se registra en el
> traspaso de cada sesión, sin fijarlo por suposición.

## Perfiles activos (Anthropic)

| ID | Perfil | Superficie | Estado | Herramientas | Uso |
|---|---|---|---|---|---|
| `claude-coordinator` | Coordinador técnico | Claude Code local (sesión principal) | `online` | repo, shell, git, Python, trimesh, GitHub (`gh`) | tareas, ramas, delegación, jueces, integración, PR y traspaso |
| `claude-core-implementer` | Implementador de núcleo | Subagente `.claude/agents/core-implementer.md` | `online` | repo, shell, git, Python, trimesh (worktree propio) | Python, recetas, geometría, determinismo y tests |
| `claude-studio-implementer` | Implementador Studio | Subagente `.claude/agents/studio-implementer.md` | `online` | repo, shell, git, Python, trimesh (worktree propio) | backend, interfaz y pruebas de Studio |
| `claude-dcc-specialist` | Especialista DCC | Subagente `.claude/agents/dcc-specialist.md` | `standby` | repo, shell, git, Python, trimesh; Houdini/Blender/Unreal **sin comprobar** en esta máquina | adaptadores DCC; pasa a `online` solo con evidencia ejecutada |
| `claude-quality-reviewer` | Revisor de calidad | Subagente `.claude/agents/quality-reviewer.md` | `online_readonly` | Read, Grep, Glob (sin shell ni escritura) | relectura por otra instancia Claude (menos independiente que otro proveedor) |
| `claude-devsecops` | Guardián DevSecOps | Subagente `.claude/agents/devsecops-guardian.md` | `online_readonly` | Read, Grep, Glob (sin shell ni escritura) | **auditor DevSecOps asignado**: CI/CD, dependencias, secretos, permisos, release |
| `opus-5-cloud` | Claude Code en la nube | Claude Code cloud | `retired` | repo, shell, git, Python, trimesh | retirado (ADR-0014): la nube no lleva el hook del guard, no puede ser escritor; se conserva por el historial |
| `opus-5-phone` | Claude móvil | Claude mobile | `phone_only` | chat, review | asesoría; no cierra tareas ni verifica |
| `sonnet` | Claude Sonnet | Claude Code o API | `candidate` | depende de superficie | candidato general; registrar versión exacta |

## Perfiles retirados del flujo activo (`retired`)

Conservados por historia y benchmarks. No tienen adaptador activo.

| ID | Modelo | Proveedor | Superficie original | Por qué se conserva |
|---|---|---|---|---|
| `sol-5.6` | Sol 5.6 | OpenAI | Codex CLI local | coordinador y núcleo hasta 2026-10-17; sus entregas y duelos siguen en el ledger |
| `opus-4.8` | Opus 4.8 | Anthropic | Claude Code local | perfil en espera que nunca se activó; sustituido por los perfiles de rol |
| `opus-5-desktop` | Opus 5 Desktop | Anthropic | Claude Code local | perfil `planned/standby`; sustituido por `claude-coordinator` y `claude-dcc-specialist` |
| `kimi` | Kimi (K3) | Moonshot AI | API o pesos abiertos | nunca ejecutó nada desde este repo; ver `docs/EXTERNAL_KIMI_K3_2026-08-08.md` |
| `deepseek` | DeepSeek | DeepSeek | API o wrapper | candidato que no llegó a participar |
| `qwen` | Qwen Coder | Alibaba | local o API | candidato que no llegó a participar |
| `glm` | GLM | Zhipu AI | local o API | candidato que no llegó a participar |
| `grok-headless` | Grok | xAI | CLI headless integrada en Codex | revisor independiente previsto (ADR-0008, reemplazada) |
| `grok` | Grok | xAI | cloud o API | perfil genérico sin superficie fijada |
| `grok-build-cli` | Grok Build CLI | xAI | CLI local | tuvo adaptador en `tools/agent_coordinator.py` (retirado); categoría A verificada |
| `mistral` | Mistral coding model | Mistral AI | local o API | candidato que no llegó a participar |

## Estados

- `online`: disponible ahora en esta maquina o superficie.
- `standby`: rol definido pero deliberadamente no invocable; necesita una
  superficie real, versión y juez antes de pasar a `online`.
- `offline`: no disponible temporalmente; no compite, queda pendiente.
- `phone_only`: disponible solo en telefono/chat; puede razonar, revisar o
  proponer, pero no ejecutar repo, tests, git, trimesh ni DCC.
- `candidate`: puede participar, pero antes hay que fijar version, superficie y
  herramientas reales.
- `planned`: perfil preparado para una superficie que todavía no se ha
  comprobado; no puede cerrar tareas hasta pasar `/inicio` y cambiar a `online`.
- `retired`: sacado del flujo activo por decisión del usuario (ADR-0014). El
  generador de comportamientos lo trata como no ejecutable y ningún adaptador lo
  lanza. El perfil y sus resultados se conservan como historia; **no** se borra
  ni se reescribe como si lo hubiera hecho Claude.
- `online_readonly`: disponible y autónomo para arrancar, pero deliberadamente
  sin shell ni escritura. Puede auditar y emitir hallazgos; no ejecuta jueces
  (los corre el coordinador o la CI) y nunca fusiona ni despliega. La ausencia
  de ejecución es el control de seguridad, no una carencia que deba suplirse
  concediéndole más permisos.

## Grok headless en Codex (2026-08-07) — HISTÓRICO

> Retirado del flujo activo el 2026-10-17 (ADR-0014). Se conserva el análisis
> original abajo, sin editar; ya no hay revisor de otro proveedor.


El usuario tiene Grok integrado de forma **headless en Codex** para DevSecOps.
Ese rol lo ocupa ahora Claude (`claude-devsecops`), así que Grok se reasigna a lo
que el proyecto llevaba pidiendo sin poder cubrirlo: **revisor independiente**.

Por qué encaja mejor ahí que en el puesto de auditor:

- `docs/MULTI_AGENT_AUTOMATION.md` mantiene `independent reviewer -> proveedor
  distinto` como nodo separado del guardián. Con Sol y Claude cubriendo autoría y
  auditoría, el hueco real es el tercer proveedor.
- La auditoría del 2026-08-07 dejó pendiente un cruce externo justamente porque
  Claude modificó el rol de Claude. Grok es el primer candidato con superficie
  para hacerlo sin compartir familia de modelo.
- Y es el rival natural del **primer duelo de categoría I**, que es lo que
  decidirá con datos si el rol DevSecOps cambia de manos.

Queda en `standby`, no en `online`, por la regla del propio registro: su
superficie existe pero **sus herramientas no se han comprobado desde el repo**.
Antes de que pueda cerrar nada o puntuar en un duelo hay que verificar, con
evidencia ejecutada, qué le expone Codex: ¿repo?, ¿shell?, ¿git?, ¿puede correr
`tools/session_check.py`? Su primera sesión debe demostrarlo y registrarlo aquí.

Aviso de privacidad que aplica: si la integración manda contexto a la API de xAI,
no debe recibir masters propietarios ni secretos (ver la regla de privacidad más
abajo). Para categorías B y G sigue prefiriéndose superficie local.

## Kimi K3 (2026-08-08) — HISTÓRICO

> Retirado del flujo activo el 2026-10-17 (ADR-0014). Análisis conservado.


Se leyó el repositorio y el informe técnico de Moonshot: análisis en
[`docs/EXTERNAL_KIMI_K3_2026-08-08.md`](EXTERNAL_KIMI_K3_2026-08-08.md). Lo que
importa para este registro, en tres puntos:

- **Sigue en `standby`, y por la regla del propio registro:** su superficie existe
  —API compatible y pesos abiertos— pero **no se ha ejecutado nada desde este
  repo**. Ninguna herramienta comprobada, ninguna fila de evidencia.
- **Si algún día entra, entra como modelo externo.** Los subagentes de Claude Code
  corren sobre modelos Claude; usar K3 exigiría una clave de API del usuario
  (tráfico saliente hacia un tercero) o alojar 2,8 T de pesos. Ninguna de las dos
  la puede decidir un agente.
- **La regla de privacidad de abajo se le aplica sin excepción**, y aquí con un
  motivo concreto: Moonshot **publica** una evaluación de capacidad ofensiva de su
  propio modelo —14 de 36 tareas de desarrollo de exploits— precisamente porque no
  rechaza esas tareas. Un modelo así, sobre API externa, no recibe workflows,
  permisos ni manejo de secretos.

De esta lectura salió un cambio real en el benchmark: `harness` como campo
obligatorio. El motivo está en `docs/AI_MODEL_BENCHMARK.md`.

## Rol DevSecOps asignado (2026-08-07)

El auditor DevSecOps del proyecto es **Claude** (`claude-devsecops`). Decisión
del usuario, con la base registrada en `docs/MULTI_AGENT_AUTOMATION.md`: es la
única categoría con ventaja medida para Claude en el ledger (C, n≈3), la
superficie ya existe confinada en el repo, y la regla de privacidad de abajo
desaconseja enviar workflows, permisos y manejo de secretos a una API cloud
cerrada. `grok` queda descartado para este rol **por ahora**: sigue `candidate`,
sin una sola fila en el ledger. La asignación se revisa cuando exista un duelo
de categoría I con un segundo proveedor.

Declaración máquina-legible: `standing_roles` y `team` en `.agents/tasks/queue.json`.
Invariantes verificados por `tests/test_devsecops_assignment.py`.

## Regla de privacidad

No subir masters propietarios, escenas completas ni assets valiosos a APIs
externas sin revisar terminos. Para categorias B y G, preferir modelos locales o
sesiones con repo local cuando se trabaje con assets reales.

## Campos operativos

El CLI de comportamiento vive en `tools/model_behavior.py`. Si se anade un
modelo aqui, hay que anadir tambien su perfil al registro del script y cubrirlo
con tests si cambia una decision de comportamiento.
