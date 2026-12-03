#!/usr/bin/env python
"""Puntúa duelos del benchmark y decide si la evidencia basta para fijar un rol.

El defecto del método anterior no era el método: era concluir con n=1. El
ROADMAP asignó "B → Sol" y "C → Opus" sobre una sola muestra cada uno, y
`docs/MODEL_ROLES.md` pedía n≥3 en su propio texto sin que nada lo hiciera
cumplir. Esta herramienta lo hace cumplir: emite `insufficient_evidence` y no
hay forma de que un rol quede fijado por debajo del umbral.

Prácticas que se adoptan del estado del arte:

- **Varios intentos y `pass@k`** en lugar de una pasada. Terminal-Bench ejecuta
  cada combinación modelo+agente al menos cinco veces (32.155 intentos en total)
  precisamente para controlar varianza.
- **Estimador `pass@k` insesgado** del paper de Codex/HumanEval:
  `1 - C(n-c, k) / C(n, k)`.
- **Coste y tokens como métrica de primera clase**, no como categoría aparte:
  Terminal-Bench añadió contabilidad explícita de tokens y coste de API.
- **Precisión, cobertura y penalización de falsos positivos** en auditoría.
  CyberSOCEval señala que ningún benchmark previo reportaba tasa de falsos
  positivos, "la métrica que determina la usabilidad real".
- **Marcado de contaminación por intento**, siguiendo la lógica de SWE-rebench:
  un intento sobre un fixture ya visto no puede sostener un veredicto firme.
- **Arnés declarado por intento** (`harness`), adoptado del informe técnico de
  Kimi K3 (2026-08). Ese informe da el dato que lo justifica: **el mismo modelo,
  en el mismo benchmark, saca 72,9 con un arnés y 73,7 con otro**. Sin declarar
  el andamiaje, una tabla de resultados mezcla "qué modelo es mejor" con "qué
  arnés es mejor", y no hay forma de separarlos después.

    python tools/benchmark_score.py benchmarks/results/*.json
    python tools/benchmark_score.py resultados.json --category C --json
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

# Umbrales de evidencia. Cambiarlos es una decisión de dirección, no un detalle:
# documéntalo en docs/AI_MODEL_BENCHMARK.md si los tocas.
MIN_TRIALS_PROVISIONAL = 3
MIN_TRIALS_ESTABLISHED = 5
MIN_DISTINCT_TASKS = 2
FALSE_POSITIVE_PENALTY = 0.5

#: Margen extra exigido cuando líder y rival se midieron con **arneses
#: distintos**. Es el caso normal aquí —Sol corre en Codex CLI y Claude en Claude
#: Code—, así que prohibir la comparación dejaría el benchmark inservible; lo que
#: se hace es encarecerla.
#:
#: **Es una decisión de política, no una medición.** El único dato disponible es
#: del informe de Kimi K3: 0,8 puntos sobre 100 (0,008 aquí) para un mismo modelo
#: entre dos arneses, y es una sola observación en un solo benchmark, así que
#: sirve de cota inferior y no de estimación. 0,05 es deliberadamente
#: conservador. La sección `harness_effects` del informe existe para sustituir
#: este número por uno medido en este repo: cuando haya filas propias, recalíbralo
#: y déjalo escrito en `docs/AI_MODEL_BENCHMARK.md`.
CROSS_HARNESS_MARGIN = 0.05


@dataclass(frozen=True)
class Trial:
    """Un intento: un modelo, un arnés, una tarea, una ejecución del juez.

    `harness` es el andamiaje en el que corrió el modelo —`codex-cli`,
    `claude-code`, `claude-code-web`, `kimi-code`…—, no quién juzgó el resultado
    (eso es `judged_by`). Son cosas distintas y las dos hacen falta: el arnés
    explica parte de la puntuación, el juez explica si te la puedes creer.
    """

    model: str
    category: str
    task_id: str
    harness: str
    passed: bool
    score: float
    seconds: float | None = None
    tokens: int | None = None
    usd: float | None = None
    true_positives: int | None = None
    false_positives: int | None = None
    seeded_defects: int | None = None
    contaminated: bool = False
    judged_by: str = ""
    evidence: str = ""

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Trial":
        missing = {"model", "category", "task_id", "harness"} - data.keys()
        if missing:
            raise ValueError(f"intento sin campos obligatorios: {sorted(missing)}")
        harness = str(data["harness"]).strip()
        if not harness:
            # Un `harness` vacío sería la vía de escape: cumple el esquema y no
            # dice nada. Se rechaza aquí para que no exista.
            raise ValueError("`harness` no puede estar vacío: declara el andamiaje real")
        audit = {
            key: data.get(key)
            for key in ("true_positives", "false_positives", "seeded_defects")
        }
        if audit["seeded_defects"] is not None:
            score = audit_score(
                int(audit["true_positives"] or 0),
                int(audit["false_positives"] or 0),
                int(audit["seeded_defects"]),
            )
            passed = score >= 1.0
        else:
            if "score" not in data and "passed" not in data:
                raise ValueError("un intento necesita `score`, `passed` o métricas de auditoría")
            passed = bool(data.get("passed", float(data.get("score", 0.0)) >= 1.0))
            score = float(data.get("score", 1.0 if passed else 0.0))
        if not 0.0 <= score <= 1.0:
            raise ValueError(f"score fuera de [0, 1]: {score}")
        return Trial(
            model=str(data["model"]),
            category=str(data["category"]).upper(),
            task_id=str(data["task_id"]),
            harness=harness,
            passed=passed,
            score=score,
            seconds=_optional_float(data.get("seconds")),
            tokens=_optional_int(data.get("tokens")),
            usd=_optional_float(data.get("usd")),
            true_positives=_optional_int(audit["true_positives"]),
            false_positives=_optional_int(audit["false_positives"]),
            seeded_defects=_optional_int(audit["seeded_defects"]),
            contaminated=bool(data.get("contaminated", False)),
            judged_by=str(data.get("judged_by", "")),
            evidence=str(data.get("evidence", "")),
        )


def _optional_float(value: Any) -> float | None:
    return None if value is None else float(value)


def _optional_int(value: Any) -> int | None:
    return None if value is None else int(value)


def audit_score(true_positives: int, false_positives: int, seeded: int) -> float:
    """Cobertura penalizada por falsos positivos, acotada a [0, 1].

    Un auditor que reporta veinte defectos para acertar los siete reales no es
    mejor que uno que reporta siete: la penalización lo refleja.
    """
    if seeded <= 0:
        raise ValueError("seeded_defects debe ser positivo")
    raw = (true_positives - FALSE_POSITIVE_PENALTY * false_positives) / seeded
    return max(0.0, min(1.0, raw))


def pass_at_k(trials: int, successes: int, k: int) -> float:
    """Estimador insesgado de pass@k: 1 - C(n-c, k) / C(n, k)."""
    if trials <= 0:
        raise ValueError("trials debe ser positivo")
    if not 0 <= successes <= trials:
        raise ValueError("successes debe estar entre 0 y trials")
    if k <= 0:
        raise ValueError("k debe ser positivo")
    if k > trials:
        raise ValueError("k no puede superar el número de intentos")
    if trials - successes < k:
        return 1.0
    return 1.0 - math.comb(trials - successes, k) / math.comb(trials, k)


@dataclass
class Summary:
    model: str
    category: str
    harness: str
    trials: int
    successes: int
    tasks: tuple[str, ...]
    mean_score: float
    stdev_score: float
    pass_at_1: float
    pass_at_k: float | None
    contaminated_trials: int
    mean_seconds: float | None
    total_tokens: int | None
    total_usd: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        data = {
            "model": self.model,
            "category": self.category,
            "harness": self.harness,
            "trials": self.trials,
            "successes": self.successes,
            "distinct_tasks": len(self.tasks),
            "tasks": list(self.tasks),
            "mean_score": round(self.mean_score, 6),
            "stdev_score": round(self.stdev_score, 6),
            "pass_at_1": round(self.pass_at_1, 6),
            "contaminated_trials": self.contaminated_trials,
            "notes": self.notes,
        }
        for key, value in (
            ("pass_at_k", self.pass_at_k),
            ("mean_seconds", self.mean_seconds),
            ("total_tokens", self.total_tokens),
            ("total_usd", self.total_usd),
            ("precision", self.precision),
            ("recall", self.recall),
            ("f1", self.f1),
        ):
            if value is not None:
                data[key] = round(value, 6) if isinstance(value, float) else value
        return data


def summarize(trials: Sequence[Trial]) -> Summary:
    if not trials:
        raise ValueError("no hay intentos que resumir")
    models = {item.model for item in trials}
    categories = {item.category for item in trials}
    harnesses = {item.harness for item in trials}
    if len(models) != 1 or len(categories) != 1:
        raise ValueError("summarize espera un solo modelo y una sola categoría")
    if len(harnesses) != 1:
        # Promediar dos arneses en una cifra es el error que este cambio existe
        # para impedir: la media resultante no describe ni a uno ni al otro.
        raise ValueError(
            f"summarize espera un solo arnés; llegaron {sorted(harnesses)}"
        )

    scores = [item.score for item in trials]
    successes = sum(1 for item in trials if item.passed)
    count = len(trials)
    seconds = [item.seconds for item in trials if item.seconds is not None]
    tokens = [item.tokens for item in trials if item.tokens is not None]
    usd = [item.usd for item in trials if item.usd is not None]

    audit = [item for item in trials if item.seeded_defects]
    precision = recall = f1 = None
    if audit:
        tp = sum(int(item.true_positives or 0) for item in audit)
        fp = sum(int(item.false_positives or 0) for item in audit)
        seeded = sum(int(item.seeded_defects or 0) for item in audit)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / seeded if seeded else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall) > 0
            else 0.0
        )

    notes: list[str] = []
    contaminated = sum(1 for item in trials if item.contaminated)
    if contaminated:
        notes.append(f"{contaminated}/{count} intentos marcados como contaminados")
    if not all(item.judged_by for item in trials):
        notes.append("algún intento no declara quién ejecutó el juez")

    return Summary(
        model=next(iter(models)),
        category=next(iter(categories)),
        harness=next(iter(harnesses)),
        trials=count,
        successes=successes,
        tasks=tuple(sorted({item.task_id for item in trials})),
        mean_score=statistics.fmean(scores),
        stdev_score=statistics.stdev(scores) if count > 1 else 0.0,
        pass_at_1=successes / count,
        pass_at_k=pass_at_k(count, successes, min(count, MIN_TRIALS_PROVISIONAL)),
        contaminated_trials=contaminated,
        mean_seconds=statistics.fmean(seconds) if seconds else None,
        total_tokens=sum(tokens) if tokens else None,
        total_usd=sum(usd) if usd else None,
        precision=precision,
        recall=recall,
        f1=f1,
        notes=notes,
    )


def evidence_level(summary: Summary) -> str:
    """`insufficient` | `provisional` | `established`, sin atajos."""
    if summary.trials < MIN_TRIALS_PROVISIONAL:
        return "insufficient"
    if summary.contaminated_trials:
        return "provisional"
    if summary.trials < MIN_TRIALS_ESTABLISHED:
        return "provisional"
    if len(summary.tasks) < MIN_DISTINCT_TASKS:
        return "provisional"
    return "established"


def role_verdict(summaries: Sequence[Summary]) -> dict[str, Any]:
    """Decide si una categoría tiene dueño, o dice por qué todavía no."""
    if not summaries:
        return {"decision": "no_data", "reason": "sin intentos para esta categoría"}
    category = summaries[0].category
    ranked = sorted(summaries, key=lambda item: (-item.mean_score, item.model))
    leader = ranked[0]
    level = evidence_level(leader)
    blockers: list[str] = []

    if level == "insufficient":
        blockers.append(
            f"{leader.model} tiene {leader.trials} intento(s); hacen falta "
            f"{MIN_TRIALS_PROVISIONAL} para provisional y {MIN_TRIALS_ESTABLISHED} para firme"
        )
    if leader.contaminated_trials:
        blockers.append("hay intentos contaminados: el fixture ya se había visto")
    if len(leader.tasks) < MIN_DISTINCT_TASKS:
        blockers.append(
            f"solo {len(leader.tasks)} tarea(s) distinta(s); con una sola se mide la tarea, no la categoría"
        )
    # El rival es el mejor resultado de **otro modelo**. Desde que el arnés separa
    # grupos, un mismo modelo puede aparecer dos veces en el ranking; tomar el
    # segundo puesto sin más compararía un modelo consigo mismo.
    rivals = [item for item in ranked if item.model != leader.model]
    runner_up = rivals[0] if rivals else None
    if runner_up is None:
        blockers.append("un solo modelo evaluado: no hay comparación")
    else:
        margin = leader.mean_score - runner_up.mean_score
        spread = leader.stdev_score + runner_up.stdev_score
        cross_harness = leader.harness != runner_up.harness
        required = spread + (CROSS_HARNESS_MARGIN if cross_harness else 0.0)
        if margin <= required:
            detail = (
                f"margen {margin:.3f} no supera la dispersión combinada {spread:.3f}"
            )
            if cross_harness:
                detail += (
                    f" más el recargo de {CROSS_HARNESS_MARGIN:.3f} por comparar "
                    f"{leader.harness} contra {runner_up.harness}"
                )
            blockers.append(f"{detail}: empate técnico")

    decision = "assign" if (level == "established" and not blockers) else "hold"
    verdict: dict[str, Any] = {
        "category": category,
        "decision": decision,
        "leader": leader.model,
        "leader_harness": leader.harness,
        "leader_mean_score": round(leader.mean_score, 6),
        "evidence_level": level,
        "blockers": blockers,
        "ranking": [
            {
                "model": item.model,
                "harness": item.harness,
                "mean_score": round(item.mean_score, 6),
                "trials": item.trials,
                "evidence_level": evidence_level(item),
            }
            for item in ranked
        ],
    }
    if runner_up is not None:
        verdict["runner_up"] = runner_up.model
        verdict["runner_up_harness"] = runner_up.harness
        verdict["cross_harness"] = leader.harness != runner_up.harness
    return verdict


def load_trials(paths: Iterable[Path]) -> list[Trial]:
    trials: list[Trial] = []
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload["trials"] if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise ValueError(f"{path}: se esperaba una lista de intentos")
        trials.extend(Trial.from_dict(row) for row in rows)
    return trials


def harness_effects(summaries: Sequence[Summary]) -> list[dict[str, Any]]:
    """Cuánto mueve el arnés cuando el **mismo** modelo se mide con dos.

    Es el único experimento que aísla el andamiaje del modelo, y el que permitirá
    sustituir `CROSS_HARNESS_MARGIN` por un número medido en este repo en vez de
    una política prudente. Hoy devuelve lista vacía: nadie ha hecho ese duelo
    todavía. Eso es información, no un hueco.
    """
    grouped: dict[tuple[str, str], list[Summary]] = {}
    for summary in summaries:
        grouped.setdefault((summary.model, summary.category), []).append(summary)
    effects = []
    for (model, category), group in sorted(grouped.items()):
        if len(group) < 2:
            continue
        scores = {item.harness: round(item.mean_score, 6) for item in group}
        best = max(scores.values())
        worst = min(scores.values())
        effects.append({
            "model": model,
            "category": category,
            "by_harness": scores,
            "spread": round(best - worst, 6),
            "trials": {item.harness: item.trials for item in group},
        })
    return effects


def report(trials: Sequence[Trial]) -> dict[str, Any]:
    # La clave incluye el arnés: dos ejecuciones del mismo modelo en andamiajes
    # distintos son dos resultados, no uno promediado.
    by_key: dict[tuple[str, str, str], list[Trial]] = {}
    for trial in trials:
        by_key.setdefault((trial.model, trial.category, trial.harness), []).append(trial)
    summaries = [summarize(group) for group in by_key.values()]

    by_category: dict[str, list[Summary]] = {}
    for summary in summaries:
        by_category.setdefault(summary.category, []).append(summary)

    return {
        "schema": "cartographia.benchmark-report/2",
        "thresholds": {
            "min_trials_provisional": MIN_TRIALS_PROVISIONAL,
            "min_trials_established": MIN_TRIALS_ESTABLISHED,
            "min_distinct_tasks": MIN_DISTINCT_TASKS,
            "false_positive_penalty": FALSE_POSITIVE_PENALTY,
            "cross_harness_margin": CROSS_HARNESS_MARGIN,
        },
        "summaries": [summary.as_dict() for summary in sorted(
            summaries, key=lambda item: (item.category, -item.mean_score, item.harness)
        )],
        "harness_effects": harness_effects(summaries),
        "verdicts": [role_verdict(group) for _, group in sorted(by_category.items())],
    }


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Puntúa duelos y decide si la evidencia basta para fijar un rol."
    )
    command.add_argument("results", type=Path, nargs="+", help="JSON con intentos")
    command.add_argument("--category", help="filtra por categoría (A-I)")
    command.add_argument("--json", action="store_true", help="volcado JSON")
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        trials = load_trials(args.results)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}")
        return 2
    if args.category:
        wanted = args.category.upper()
        trials = [item for item in trials if item.category == wanted]
    if not trials:
        print("error: no hay intentos que puntuar")
        return 2

    data = report(trials)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print(f"{'cat':<5}{'modelo':<16}{'arnés':<18}{'n':>3}{'tareas':>8}"
          f"{'media':>8}{'sd':>7}{'pass@1':>8}  evidencia")
    print("-" * 94)
    for row in data["summaries"]:
        print(
            f"{row['category']:<5}{row['model']:<16}{row['harness']:<18}{row['trials']:>3}"
            f"{row['distinct_tasks']:>8}{row['mean_score']:>8.3f}"
            f"{row['stdev_score']:>7.3f}{row['pass_at_1']:>8.3f}  "
            f"{evidence_level_from_row(row)}"
        )
    if data["harness_effects"]:
        print("\nefecto del arnés (mismo modelo, andamiajes distintos):")
        for effect in data["harness_effects"]:
            detalle = ", ".join(f"{k}={v:.3f}" for k, v in sorted(effect["by_harness"].items()))
            print(f"  {effect['category']} {effect['model']}: {detalle} "
                  f"→ diferencia {effect['spread']:.3f}")
    print()
    for verdict in data["verdicts"]:
        mark = "ASIGNAR" if verdict["decision"] == "assign" else "RETENER"
        print(f"[{mark}] categoría {verdict['category']}: líder {verdict['leader']} "
              f"@{verdict['leader_harness']} "
              f"({verdict['leader_mean_score']:.3f}, {verdict['evidence_level']})")
        for blocker in verdict["blockers"]:
            print(f"    · {blocker}")
    return 0


def evidence_level_from_row(row: dict[str, Any]) -> str:
    if row["trials"] < MIN_TRIALS_PROVISIONAL:
        return "insufficient"
    if row["contaminated_trials"] or row["trials"] < MIN_TRIALS_ESTABLISHED:
        return "provisional"
    if row["distinct_tasks"] < MIN_DISTINCT_TASKS:
        return "provisional"
    return "established"


if __name__ == "__main__":
    raise SystemExit(main())
