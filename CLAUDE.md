# CLAUDE.md

Instrucciones de proyecto para Claude Code. Este archivo se lee al principio
de cada sesión — se mantiene corto a propósito; el contexto largo vive en
`docs/` y se consulta bajo demanda, no se carga siempre.

@AGENTS.md

Las reglas técnicas de arriba (`AGENTS.md`) son el contrato común — no las
dupliques aquí. Este archivo solo añade lo específico de trabajar con Claude
Code en este repo. El equipo es **exclusivamente Claude** desde 2026-10-17
([ADR-0014](docs/adr/0014-equipo-exclusivamente-claude.md)).

## Dónde está cada cosa

`docs/README.md` es el índice. Los cuatro documentos de cabecera:
`PRODUCT_CHARTER.md` (qué y para quién), `ARCHITECTURE.md` (C4),
`adr/` (por qué) y `RISKS.md` (qué puede salir mal).

Nota: `/inicio` y `/cierre` fueron disparadores de Codex, no comandos de Claude
Code. Aquí el ritual está en `docs/SESSION_PROTOCOL.md`.

## Comandos

```bash
# entorno
python -m venv .venv && .venv/bin/pip install -r requirements.txt

# verificación mínima antes de dar nada por "hecho"
.venv/bin/python -m compileall -q src tests blender houdini unreal
.venv/bin/python -m unittest discover -s tests -v

# generar una pieza
.venv/bin/python -m cartographia_generator build recipes/rock_formation.json \
    -o build/out --voxel 0.35

# generar N candidatos y quedarte con los mejores (comando `select`, 5.1+)
.venv/bin/python -m cartographia_generator select recipes/rock_formation.json \
    -o build/selection --candidates 20 --keep 5
```

## Estado real y equipo

No mantengas aquí un segundo resumen que pueda quedar obsoleto. El estado vive
en `docs/ROADMAP.md` y el bloque más reciente de `docs/TRASPASOS.md`.

La sesión principal es el **coordinador técnico**: define tareas acotadas, delega
en los subagentes de `.claude/agents/` (`core-implementer`, `studio-implementer`,
`dcc-specialist`, `quality-reviewer`, `devsecops-guardian`), revisa, integra y abre
un único PR. Contrato de delegación y roles: `docs/WORKFLOW_IA.md`.

**Escritura delegada suspendida** hasta ROADMAP 7.10: el hook de contención no se
disparó en las pruebas reales (ADR-0014). Mientras tanto se delega solo lectura.

Para coordinación multiagente y seguridad lee `docs/MULTI_AGENT_AUTOMATION.md`. En
cambios de CI/CD, dependencias, permisos de agentes o release, invoca primero a
`@devsecops-guardian`; audita en solo lectura y no autoriza ni fusiona ni
despliega. La fusión la decide la CI (`gate` y `security`).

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

## Cómo trabajar en este repo

- Antes de decir "hecho": ejecuta de verdad los comandos de arriba. Si el
  cambio toca geometría, comprueba `is_watertight` con trimesh — no basta con
  que el código "debería" producir una malla válida.
- No mezcles cambios de adaptadores DCC (Blender/Houdini/Unreal) con cambios
  del núcleo Python en el mismo commit.
- Cierra cada sesión con un commit + una entrada nueva en `docs/TRASPASOS.md`
  (formato definido en `docs/WORKFLOW_IA.md`): qué cambió, qué se verificó y
  cómo, qué queda pendiente. Sin esto, la siguiente sesión (con cualquier IA)
  repite el trabajo de averiguar qué pasó — es justo el problema que este
  proceso existe para evitar.
