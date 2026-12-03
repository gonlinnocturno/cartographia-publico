# Ledger de benchmark de modelos

Registro vivo para comparar modelos agentes en Cartographia. Mas reciente arriba.

## Columnas

| Campo | Significado |
|---|---|
| Fecha | dia de cierre del duelo o prueba |
| Cat | categoria A-I de `docs/AI_MODEL_BENCHMARK.md` |
| Modelo | modelo exacto si se conoce |
| Superficie | Codex CLI, Claude Code, API, local wrapper, etc. Es el gemelo legible del campo `harness` de `benchmarks/results/`: si aquí pone "Claude Code", allí pone `claude-code` |
| Comportamiento | salida de `tools/model_behavior.py` |
| Tarea | trabajo acotado ejecutado |
| Juez | comando o criterio objetivo |
| Resultado | metricas reales o estado pendiente |
| Evidencia | archivos, commits o reports |

## Ledger

| Fecha | Cat | Modelo | Superficie | Comportamiento | Tarea | Juez | Resultado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| 2026-08-08 | — | (metodo) | — | — | Revision 3: `harness` obligatorio por intento, recargo de margen entre arneses distintos y seccion `harness_effects` | `tools/benchmark_score.py` + `tests/test_benchmark_score.py` | 36 tests; el historico recodificado revela que **los duelos de B comparaban codex-cli contra claude-code con margen 0,030**, por debajo del recargo | `docs/AI_MODEL_BENCHMARK.md`, `docs/EXTERNAL_KIMI_K3_2026-08-08.md` |
| 2026-08-08 | — | Kimi K3 (`kimi-k3`) | API Moonshot / pesos abiertos | (sin perfil) | Lectura del repo y del informe tecnico; no se ejecuto el modelo | — | `standby`: cifras publicadas por el proveedor y terceros, cero intentos propios | `docs/EXTERNAL_KIMI_K3_2026-08-08.md`, `docs/MODEL_REGISTRY.md` |
| 2026-08-07 | — | (metodo) | — | — | Revision 2 del benchmark: umbrales de evidencia ejecutables, fixtures descontaminados y penalizacion de falsos positivos | `tools/benchmark_score.py` | historico recodificado: **A, B y C salen `insufficient` y quedan retenidos**; ningun rol se fija con n=1 | `docs/AI_MODEL_BENCHMARK.md`, `benchmarks/results/historico_2026-07.json` |
| 2026-08-07 | I | Grok (`grok-headless`) | CLI headless en Codex | (pendiente) | Registrado como revisor independiente; primer rival de categoria I | por definir | `standby`: superficie declarada, herramientas sin comprobar desde el repo | `docs/MODEL_REGISTRY.md` |
| 2026-08-07 | I | Claude (`claude-devsecops`) | Subagente Claude Code, solo lectura | `devsecops_guardian_readonly` | Asignacion del rol DevSecOps del proyecto (decision del usuario: Claude frente a Grok) | `session_check.py --geometry` + `tests/test_devsecops_assignment.py` | asignado; 8/8 invariantes de permisos verdes; sin escritura, fusion ni despliegue | `docs/MULTI_AGENT_AUTOMATION.md`, `.agents/tasks/queue.json` |
| 2026-08-07 | I | Grok | cloud/API | (sin perfil) | Mismo puesto, descartado por ahora | ledger | no compite: sigue `candidate`, cero filas de evidencia en este repo | `docs/MODEL_REGISTRY.md` |
| 2026-08-03 | I | Sol 5.6 | Codex local | `devsecops_guardian` | Incorporar rol Opus escritorio y contrato DevSecOps | `python -m unittest tests.test_model_behavior -v` | 10/10 tests; Opus queda `planned`; auditor sin shell/escritura | `docs/MULTI_AGENT_AUTOMATION.md`, `.claude/agents/devsecops-guardian.md` |
| 2026-07-26 | B | Sol 5.6 | Codex CLI local | `dcc_builder_verifier` | Recheck duelo templo real, sin relanzar Houdini | `tools/score_bits.py build/fracture_sol --label sol_recheck` | 25 bits; 25/25 watertight; 25/25 una componente; 10.490-71.820 triangulos/bit | build local `fracture_sol` |
| 2026-07-26 | B | Opus 4.8 | Claude Code local | `dcc_builder_verifier` | Recheck duelo templo real, sin relanzar Houdini | `tools/score_bits.py build/fracture_opus --label opus_recheck` | 33 bits; 32/33 watertight; 33/33 una componente; 20-30.128 triangulos/bit | build local `fracture_opus` |
| 2026-07-26 | D | Opus 5 | Claude mobile | `phone_architect_review_only` | Reasignacion temporal por disponibilidad solo en telefono | contrato de comportamiento | Puede revisar/disenar; no ejecuta repo, tests, `trimesh` ni DCC | `docs/SESSION_PROTOCOL.md`, `docs/MODEL_REGISTRY.md` |
| 2026-07-26 | F | Sol 5.6 | Codex CLI local | `context_reader` | Arranque de sesion y lectura de estado | `session_check.py --geometry` | VERDE; 12 tests; 12/12 categorias watertight y 1 componente | sesion actual |
| 2026-07-25 | G | Sol 5.6 | Codex CLI local | `asset_pipeline_runner` | Banco 12x2 de tecnologias 3D + PNG | Houdini + `validate_technology_examples.py` + Blender | 24/24 watertight, 24/24 una componente, 24/24 dentro de limites | `docs/TECHNOLOGY_EXAMPLES_2026-07-25.md`, commit `c7ed8b2` |
| 2026-07-25 | B | Sol 5.6 | Codex CLI local | `dcc_builder_verifier` | Fractura solida de templo real | `tools/score_bits.py build/fracture_sol --label sol` | 25/25 watertight, 25/25 una componente, 47,75 s | `tools/houdini_fracture_solid_sol.py` |
| 2026-07-25 | B | Opus 4.8 | Claude Code local | `dcc_builder_verifier` | Fractura solida de templo real | `tools/score_bits.py build/fracture_opus --label opus` | 32/33 watertight, 33/33 una componente, 51,086 s | `tools/houdini_fracture_solid.py` |
| 2026-07-24 | A | Sol 5.6 | Codex CLI local | `core_implementer` | Filtro de bits STL | `python tools/session_check.py` | tests y gate verde; 160,828 s en categoria E | `tools/filter_bits_sol.py`, `tests/test_filter_bits_sol.py` |
| 2026-07-24 | C | Sol 5.6 | Codex CLI local | `auditor` | Auditoria de `audit_target.py` | clave humana pendiente | 7 defectos reportados; pendiente de clave | `docs/duels/audit_sol.md` |
| 2026-07-24 | D | Sol 5.6 | Codex CLI local | `architect` | Integracion de masters con instances | revision humana pendiente | propuesta entregada | `docs/duels/arch_sol.md` |

## Como anadir una fila

1. Generar el comportamiento con `tools/model_behavior.py`.
2. Ejecutar el juez si la superficie puede hacerlo.
3. Anotar metricas, no adjetivos.
4. Si otro modelo esta offline, dejarlo como pendiente, no inventar resultado.
