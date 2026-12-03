# ADR-0007: Umbrales de evidencia ejecutables en el benchmark

- **Estado:** Aceptada
- **Fecha:** 2026-08-07
- **Decide:** Usuario, a propuesta de Claude
- **Afecta a:** `docs/AI_MODEL_BENCHMARK.md`; `tools/benchmark_score.py`; `docs/MODEL_ROLES.md`

## Contexto

El benchmark asignaba roles con **una sola muestra**: "B → Sol" y "C → Opus" se
fijaron con n=1 cada uno, mientras `docs/MODEL_ROLES.md` pedía n≥3 en su propio
texto. Además, el fixture de auditoría `tools/duels/audit_target.py` está
versionado desde julio: cualquiera pudo verlo, así que ese duelo medía memoria
tanto como capacidad.

## Opciones consideradas

1. **Dejarlo como estaba** y confiar en la disciplina. En contra: es lo que ya
   había fallado; la regla existía y nadie la aplicaba.
2. **Umbrales ejecutables en una herramienta** que se niegue a concluir por
   debajo del mínimo.
3. **Copiar un benchmark externo entero** (SWE-bench, Terminal-Bench). En
   contra: miden capacidad general de programación, no las categorías de este
   proyecto ni sus jueces.

## Decisión

Opción 2, tomando prácticas concretas de los benchmarks de referencia:
`insufficient` con <3 intentos, `provisional` con <5 o con contaminación o con
una sola tarea, `established` solo con ≥5 intentos limpios sobre ≥2 tareas y
margen sobre la dispersión. Fixtures de auditoría generados por duelo, y
falsos positivos penalizados.

## Consecuencias

- **Los roles ya asignados dejan de sostenerse:** pasado el histórico por la
  herramienta, A, B y C salen `insufficient` y quedan retenidos. Es incómodo y
  es correcto.
- Un duelo pasa de ser una tarde a ser ≥5 intentos sobre ≥2 tareas. Cuesta más.
- El ROADMAP ya no puede citar el ledger como si hubiera medido lo que no midió.
- Que un rol esté retenido no paraliza el trabajo: el reparto operativo sigue en
  el ROADMAP.

## Evidencia

PR #9; `benchmarks/results/historico_2026-07.json`; Terminal-Bench (≥5
ejecuciones por combinación), SWE-Bench Pro y SWE-rebench (contaminación),
CyberSOCEval (tasa de falsos positivos).
