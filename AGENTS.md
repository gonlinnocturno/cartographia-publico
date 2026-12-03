# Instrucciones para agentes — Cartographia

> **Antes de nada:** empieza por `docs/README.md`, el índice de documentación.
> Para saber qué es el producto y cuándo está terminado, `docs/PRODUCT_CHARTER.md`;
> para la arquitectura (modelo C4), `docs/ARCHITECTURE.md`; para por qué se
> decidió algo, `docs/adr/`. Después, lee `docs/WORKFLOW_IA.md`. Define el proceso de trabajo
> del equipo de agentes Claude y el usuario, y el contrato de qué significa
> "terminado". Este archivo (`AGENTS.md`) son las reglas técnicas del código;
> ese otro es el proceso. Trabaja siempre contra el repositorio git real, y
> cierra cada sesión con un commit + nota de traspaso en `docs/TRASPASOS.md`.

## Ritual de sesión

> **Equipo exclusivamente Claude desde 2026-10-17**
> ([ADR-0014](docs/adr/0014-equipo-exclusivamente-claude.md)). Las instrucciones
> anteriores para Codex/Sol (disparadores `INICIO`/`CIERRE`, `git push origin main`)
> quedan **sustituidas** y se conservan sin editar en
> `docs/PROMPTS_SUSTITUIDOS_2026-10-17.md`. `main` está protegido: nadie empuja
> a `main`.

Protocolo completo en `docs/SESSION_PROTOCOL.md`. En resumen:

- **Arranque:** `git pull --rebase origin main`; `python tools/agents_check.py` y
  la lista de PR abiertos (`gh pr list`); el gate
  `python tools/session_check.py --geometry` (si sale ROJO, distingue entorno de
  proyecto antes de culpar a nadie); después `docs/ROADMAP.md` y el último bloque
  de `docs/TRASPASOS.md`.
- **Cierre:** gate VERDE, `CHANGELOG.md`/`docs/ROADMAP.md` si aplica, commit en una
  rama `claude/<id>-<desc>`, bloque en `docs/TRASPASOS.md`, **un** PR contra `main`
  con el auto-merge armado. Sin force-push, sin saltarse protecciones y sin borrar
  ramas o worktrees por iniciativa propia.

**Acceso a herramientas:** la sesión coordinadora corre en Claude Code local y
puede ejecutar y verificar DCC solo si la herramienta está instalada y se
comprueba en esa máquina. Los subagentes escritores trabajan en su worktree, sin
`gh`, sin `git push` y sin tocar `.claude/`, `.github/`, `.agents/` ni este
archivo (lo impone `tools/guard_writer.py`). Ver `docs/SESSION_PROTOCOL.md`.

## Objetivo
Desarrollar un generador procedural de bits y terreno para impresión 3D, con dimensiones exactas en milímetros, semillas reproducibles, aleatoriedad limitada por reglas artísticas y exportación STL/OBJ/GLB.

## Idioma y comunicación
- Responder al usuario en español.
- Explicar cambios de forma práctica y verificable.
- No afirmar que Blender, Houdini o Unreal se han probado si no se ejecutaron realmente.

## Fusión: la CI es el único gate

Un PR entra cuando pasan `gate` y `security`. No hace falta aprobación; con
auto-merge la fusión es automática. No existe revisión humana obligatoria: se
descartó porque GitHub no permite aprobar tus propios PR y aquí todos salen de
la misma cuenta.

Al abrir un PR, **arma el auto-merge en ese PR** ("Enable auto-merge" o
`enable_pr_auto_merge`): "Allow auto-merge" solo habilita la función, no la
aplica sola, y sin armarlo el PR se queda esperando con la CI verde.

Si un PR no fusiona con los checks obligatorios en verde, sin reviews y con la
base al día, revisa **los dos** sistemas de protección: Settings → Rules y
Settings → Branches. Sus requisitos se suman y la regla clásica no aparece en la
pantalla de Rules (nos costó una sesión el 2026-08-07).

Consecuencia práctica para ti: **al añadir un control de seguridad, añade su
test en el mismo cambio.** Sin revisión obligatoria, un control sin test no lo
protege nadie. Los invariantes vivos están en
`tests/test_devsecops_assignment.py` y `tests/test_ci_workflow_integrity.py`.
Detalle y motivos en `docs/MULTI_AGENT_AUTOMATION.md`.

## Antes de abrir un PR: comprobar a los demás agentes

Regla del usuario (2026-08-09). **Cada vez que se abre un PR o se detectan
cambios en git**, hay que mirar qué están haciendo los demás antes de seguir:

```bash
.venv/bin/python tools/agents_check.py
```

Sale 0 si no hay colisión de código y 1 si la hay. Distingue dos cosas que no se
leen igual: colisión en `CHANGELOG.md` / `docs/ROADMAP.md` / `docs/TRASPASOS.md`
—esperada, todo agente los toca, se resuelve rebasando— y colisión en cualquier
otro fichero, que significa dos agentes editando lo mismo y hay que hablarlo.

**Por qué una herramienta y no "míralo a mano".** La primera comprobación manual
de esta regla dio **13 colisiones con Sol cuando las reales eran 3**: `git diff
main HEAD` con dos puntos incluye lo que `main` ganó después de la bifurcación.
La herramienta usa siempre la base de fusión, y además descarta ramas dormidas,
que en la primera versión llegaron a inventar una colisión de código.

**Lo que no cubre:** los PR abiertos. `agents_check.py` funciona sin red a
propósito, así que ve ramas empujadas, no PR. Al abrir un PR hay que mirar
también la lista de PR abiertos en GitHub.

## Auditor DevSecOps (obligatorio antes de tocar CI o permisos)

El rol está **asignado a Claude** (`claude-devsecops`, subagente
`.claude/agents/devsecops-guardian.md`) desde 2026-08-07. Es autónomo: arranca
por su cuenta y emite la auditoría completa. Es de **solo lectura**: sin shell,
sin escritura, sin fusionar y sin desplegar.

- Antes de cambiar CI/CD, workflows, dependencias, secretos, permisos de agentes
  o release, pásalo primero por él. Su salida es una auditoría, **no** una
  autorización para fusionar o desplegar.
- Los escáneres deterministas (gate, Ruff, pip-audit, Gitleaks) los ejecuta el
  coordinador o la CI, nunca el auditor.
- No le concedas escritura, `Bash` ni capacidad de fusión: sería relajar un
  control, y `tests/test_devsecops_assignment.py` pondrá el gate en rojo.
- Registro: `docs/MODEL_REGISTRY.md`, `standing_roles` en
  `.agents/tasks/queue.json`, decisión y base en `docs/MULTI_AGENT_AUTOMATION.md`.

## Reglas técnicas no negociables
- La escala pública se expresa en milímetros.
- Todo detalle que deba aparecer en el STL debe ser geometría real; no depender de Bump, normales o materiales.
- Mantener resultados deterministas para una misma receta y semilla.
- Procurar una sola carcasa cerrada, base inferior plana y límites dimensionales respetados.
- No romper recetas existentes sin migración o compatibilidad explícita.
- Mantener el núcleo independiente de Blender, Houdini y Unreal; sus adaptadores son opcionales.
- Priorizar código Python legible, tipado cuando aporte valor y con manejo de errores.

## Plataforma objetivo actual
- Windows 10/11.
- Python normal con NumPy, SciPy, scikit-image y trimesh.
- Blender 5.2 como visor/finalizador opcional.
- Houdini Apprentice como laboratorio opcional y no comercial.
- Unreal Engine como compositor/visor opcional.

## Comandos de referencia
Instalación en Windows:

```bat
setup_windows.bat
```

Pruebas:

```bat
run_tests_windows.bat
```

Generar roca:

```bat
generate_rock_windows.bat
```

Generar todas las categorías:

```bat
generate_all_windows.bat
```

CLI directa:

```bat
python -m cartographia_generator build recipes\rock_formation.json -o build\rock_standard --voxel 0.35
```

## Criterios de aceptación mínimos
- `python -m compileall` sin errores.
- Todas las pruebas existentes pasan.
- Misma semilla produce el mismo plan.
- Cambio de semilla modifica la composición.
- El resultado respeta las dimensiones de receta.
- Informe de malla incluye componentes, watertight, volumen, triángulos y dimensiones.
- Los cambios relevantes se documentan en `CHANGELOG.md`.

## Prioridad artística
La calidad final no debe basarse únicamente en ruido aplicado a primitivas. Combinar:
1. assets maestros esculpidos;
2. reglas de composición específicas por categoría;
3. detalle geométrico procedural;
4. validación y selección de variantes.
