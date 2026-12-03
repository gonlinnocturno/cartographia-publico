#!/usr/bin/env python
"""Prepara y valida un duelo de arnés: el mismo modelo, dos andamiajes.

Es el único experimento que aísla el andamiaje del modelo, y el que debe
sustituir el `CROSS_HARNESS_MARGIN = 0.05` de `tools/benchmark_score.py` —hoy una
política prudente tomada de un dato ajeno— por un número medido en este repo.

    # 1. preparar (genera fixtures, claves y el esqueleto de resultados)
    python tools/duels/harness_duel.py plan --model claude-opus-5 \\
        --harness claude-code-web --harness codex-cli --seed 8801

    # 2. ejecutar cada brazo, en sesiones separadas, y rellenar el esqueleto

    # 3. comprobar que el duelo mide lo que dice medir
    python tools/duels/harness_duel.py check build/duels/8801/results.json

    # 4. puntuar
    python tools/benchmark_score.py build/duels/8801/results.json

**Qué comprueba el paso 3, y por qué es el que importa.** Un duelo mal diseñado
da un número igual de bonito y no mide nada: si un brazo hizo las tareas
{t1, t2} y el otro {t1, t3}, la diferencia entre brazos mezcla arnés y tarea. El
subcomando `check` rechaza el duelo *antes* de que nadie interprete el resultado.

**Dos límites, dichos antes de empezar:**

1. **La ceguera entre brazos no se puede comprobar con un test.** Si el segundo
   brazo lo corre la misma sesión que el primero, ya conoce la respuesta y el
   duelo no vale. Es una precondición del operador, no del código.
2. **La contaminación importa menos aquí que en un duelo entre modelos.** El mismo
   modelo se enfrenta a sí mismo, así que la exposición previa afecta a los dos
   brazos y en buena parte se cancela — siempre que sea **simétrica**. `check`
   exige esa simetría; no puede exigir que no exista.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for extra in (REPO / "tools", REPO / "tools" / "duels"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from benchmark_score import (  # noqa: E402
    CROSS_HARNESS_MARGIN,
    FALSE_POSITIVE_PENALTY,
    MIN_TRIALS_PROVISIONAL,
)
from seed_audit_fixture import DEFECTS  # noqa: E402
from seed_audit_fixture import build as build_fixture  # noqa: E402

SPEC_SCHEMA = "cartographia.harness-duel/1"

#: Dos tareas es el mínimo del benchmark: con una sola se mide la tarea, no la
#: categoría.
DEFAULT_TASKS = 2

#: Tres intentos por brazo y tarea: el umbral de evidencia provisional.
DEFAULT_TRIALS = MIN_TRIALS_PROVISIONAL

#: Mitad del catálogo por tarea, y el número sale de un conflicto real entre dos
#: requisitos:
#:
#: - **Resolución.** La puntuación de auditoría avanza a saltos de
#:   `FALSE_POSITIVE_PENALTY / defectos`. Cuantos más defectos, más fino el juez.
#: - **Tareas distintas.** `seed_audit_fixture.build()` muestrea del catálogo, así
#:   que pedir los 12 de 12 devuelve **el mismo conjunto barajado** en las dos
#:   tareas: dejarían de ser dos tareas y el duelo mediría una sola.
#:
#: Con 6 el solapamiento esperado entre las dos tareas es la mitad, y la media del
#: brazo —seis intentos— avanza a saltos de 0,0139, de sobra por debajo del 0,05
#: que se quiere medir. `plan` imprime el solapamiento real para que se vea.
DEFAULT_DEFECTS = len(DEFECTS) // 2


def task_seed(master_seed: int, index: int) -> int:
    """Semilla de la tarea `index`. Determinista y reproducible desde la maestra."""
    return master_seed * 1000 + index


def resolution(defects: int, trials: int, tasks: int) -> dict[str, Any]:
    """Qué diferencia puede llegar a distinguir este duelo.

    Distingue dos cosas que se confunden: la **granularidad** —el salto mínimo del
    juez, que es aritmética y se conoce de antemano— y la **resolución real**, que
    la fija la dispersión y no se conoce hasta ejecutar. Publicar solo la primera
    haría parecer el duelo más fino de lo que es.

    El brazo promedia `tareas × intentos` valores, y es esa media la que compara
    `harness_effects`; por eso el salto que importa es el de la media, no el del
    intento suelto.
    """
    step = FALSE_POSITIVE_PENALTY / defects
    per_arm = trials * tasks
    return {
        "step_per_trial": round(step, 6),
        "trials_per_arm": per_arm,
        "step_of_arm_mean": round(step / per_arm, 6),
        "margin_under_test": CROSS_HARNESS_MARGIN,
        "arm_mean_resolves_margin": step / per_arm <= CROSS_HARNESS_MARGIN,
        "caveat": (
            "La granularidad es el límite aritmético, no el práctico. El límite "
            "real es la dispersión entre intentos, que se desconoce hasta ejecutar: "
            "si sale mayor que el efecto, el duelo no concluye y hacen falta más "
            "intentos, no una lectura más optimista."
        ),
    }


def task_overlap(keys: list[dict[str, Any]]) -> dict[str, Any]:
    """Cuánto comparten las tareas entre sí. Cero solapamiento sería lo ideal.

    Se mide y se publica porque el generador muestrea de un catálogo de doce: dos
    tareas siempre comparten algo, y cuanto más comparten, menos independientes
    son. Un solapamiento total significaría que hay una sola tarea disfrazada.
    """
    sets = [{item["id"] for item in key["defects"]} for key in keys]
    shared = set.intersection(*sets) if sets else set()
    union = set.union(*sets) if sets else set()
    return {
        "defect_ids_per_task": [sorted(group) for group in sets],
        "shared": sorted(shared),
        "shared_count": len(shared),
        "distinct_total": len(union),
        "fully_overlapping": len(sets) > 1 and all(group == sets[0] for group in sets),
    }


def duel_spec(
    model: str,
    harnesses: list[str],
    seed: int,
    *,
    tasks: int = DEFAULT_TASKS,
    trials: int = DEFAULT_TRIALS,
    defects: int = DEFAULT_DEFECTS,
    category: str = "C",
) -> dict[str, Any]:
    """Describe el duelo completo. No ejecuta nada."""
    unique = list(dict.fromkeys(h.strip() for h in harnesses if h.strip()))
    if len(unique) < 2:
        raise ValueError("un duelo de arnés necesita al menos dos arneses distintos")
    if tasks < DEFAULT_TASKS:
        raise ValueError(f"hacen falta al menos {DEFAULT_TASKS} tareas distintas")
    if trials < MIN_TRIALS_PROVISIONAL:
        raise ValueError(
            f"hacen falta al menos {MIN_TRIALS_PROVISIONAL} intentos por brazo y tarea"
        )
    if not 1 <= defects <= len(DEFECTS):
        raise ValueError(f"defects debe estar entre 1 y {len(DEFECTS)}")
    return {
        "schema": SPEC_SCHEMA,
        "model": model,
        "harnesses": unique,
        "category": category.upper(),
        "seed": seed,
        "defects_per_task": defects,
        "trials_per_arm_and_task": trials,
        "task_ids": [f"harness-audit-{task_seed(seed, i)}" for i in range(tasks)],
        "total_trials": len(unique) * tasks * trials,
        "resolution": resolution(defects, trials, tasks),
    }


def skeleton(spec: dict[str, Any]) -> dict[str, Any]:
    """Esqueleto de resultados con `model`, `harness` y `task_id` ya puestos.

    Se rellena lo que se midió, no lo que se es: así `harness` no se puede olvidar
    —es obligatorio desde 2026-08-08— ni rellenar de memoria al final.
    """
    rows = []
    for harness in spec["harnesses"]:
        for task_id in spec["task_ids"]:
            for attempt in range(spec["trials_per_arm_and_task"]):
                rows.append({
                    "model": spec["model"],
                    "category": spec["category"],
                    "harness": harness,
                    "task_id": task_id,
                    "attempt": attempt + 1,
                    "seeded_defects": spec["defects_per_task"],
                    "true_positives": None,
                    "false_positives": None,
                    "contaminated": False,
                    "judged_by": "",
                    "evidence": "",
                })
    return {
        "note": (
            f"Duelo de arnés {spec['model']}: {' vs '.join(spec['harnesses'])}. "
            "Rellena true_positives, false_positives, judged_by y evidence por "
            "intento. Los brazos se ejecutan en SESIONES SEPARADAS: si el segundo "
            "ve el primero, el duelo no mide el arnés."
        ),
        "spec": spec,
        "trials": rows,
    }


def check_design(payload: dict[str, Any]) -> list[str]:
    """Problemas de **diseño** del duelo. Lista vacía = el duelo puede medir.

    No juzga el resultado: juzga si el resultado significaría algo.
    """
    rows = payload.get("trials")
    if not isinstance(rows, list) or not rows:
        return ["el fichero no contiene intentos"]

    problems: list[str] = []
    models = {row.get("model") for row in rows}
    if len(models) != 1:
        problems.append(
            f"un duelo de arnés compara un solo modelo consigo mismo; hay {sorted(models)}"
        )

    arms: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        harness = str(row.get("harness", "")).strip()
        if not harness:
            problems.append("hay intentos sin `harness`: el campo es obligatorio")
            return problems
        arms.setdefault(harness, []).append(row)

    if len(arms) < 2:
        problems.append(
            f"solo un arnés ({list(arms)}): no hay nada que comparar"
        )
        return problems

    task_sets = {harness: {r.get("task_id") for r in group} for harness, group in arms.items()}
    reference = next(iter(task_sets.values()))
    for harness, tasks in task_sets.items():
        if tasks != reference:
            problems.append(
                f"el brazo {harness} hizo {sorted(tasks)} y otro hizo {sorted(reference)}: "
                "la diferencia mezclaría arnés y tarea"
            )
    if len(reference) < DEFAULT_TASKS:
        problems.append(
            f"solo {len(reference)} tarea(s) distinta(s); hacen falta {DEFAULT_TASKS}"
        )

    for harness, group in sorted(arms.items()):
        if len(group) < MIN_TRIALS_PROVISIONAL:
            problems.append(
                f"el brazo {harness} tiene {len(group)} intento(s); hacen falta "
                f"{MIN_TRIALS_PROVISIONAL}"
            )

    # Reparto por tarea: 4 intentos en una tarea y 2 en otra no es el mismo duelo
    # en los dos brazos, aunque los totales coincidan.
    counts = {
        harness: {task: sum(1 for r in group if r.get("task_id") == task)
                  for task in sorted(reference)}
        for harness, group in arms.items()
    }
    baseline = next(iter(counts.values()))
    for harness, per_task in counts.items():
        if per_task != baseline:
            problems.append(
                f"el brazo {harness} reparte los intentos como {per_task} y otro como "
                f"{baseline}: los brazos no son comparables"
            )

    contaminated = {
        harness: sum(1 for r in group if r.get("contaminated")) for harness, group in arms.items()
    }
    if len(set(contaminated.values())) > 1:
        problems.append(
            f"contaminación asimétrica {contaminated}: en un duelo de arnés la "
            "exposición previa solo se cancela si afecta igual a los dos brazos"
        )

    unfilled = sum(
        1 for row in rows
        if row.get("true_positives") is None and "score" not in row and "passed" not in row
    )
    if unfilled:
        problems.append(f"{unfilled}/{len(rows)} intentos sin resultado: el esqueleto está sin rellenar")
    missing_judge = sum(1 for row in rows if not str(row.get("judged_by", "")).strip())
    if missing_judge:
        problems.append(f"{missing_judge}/{len(rows)} intentos no declaran quién ejecutó el juez")

    return problems


def find_disjoint_seed(start: int, tasks: int, defects: int, limit: int = 2000) -> int | None:
    """Primera semilla ≥ `start` cuyas tareas no comparten ni un defecto.

    El solapamiento entre tareas es el confundido más tonto de este duelo: si las
    dos tareas comparten defectos, un intento arrastra información al siguiente.
    Se puede eliminar del todo buscando la semilla adecuada, y buscarla es barato,
    así que no hay razón para conformarse con un solapamiento parcial.

    Devuelve `None` si es imposible: `tareas × defectos` no cabe en el catálogo.
    """
    if tasks * defects > len(DEFECTS):
        return None
    for candidate in range(start, start + limit):
        sets = [
            {item["id"] for item in build_fixture(task_seed(candidate, i), defects)[1]["defects"]}
            for i in range(tasks)
        ]
        if not set.intersection(*sets):
            return candidate
    return None


def _cmd_plan(args: argparse.Namespace) -> int:
    seed = args.seed
    if args.disjoint:
        found = find_disjoint_seed(seed, args.tasks, args.defects)
        if found is None:
            print(
                f"error: no caben {args.tasks} tareas de {args.defects} defectos "
                f"disjuntos en un catálogo de {len(DEFECTS)}; baja --defects o --tasks"
            )
            return 2
        if found != seed:
            print(f"nota: semilla {seed} -> {found}, la primera con tareas disjuntas\n")
        seed = found
    args.seed = seed
    try:
        spec = duel_spec(
            args.model, args.harness, seed,
            tasks=args.tasks, trials=args.trials, defects=args.defects,
        )
    except ValueError as exc:
        print(f"error: {exc}")
        return 2

    out = Path(args.out) if args.out else REPO / "build" / "duels" / str(seed)
    out.mkdir(parents=True, exist_ok=True)
    keys = []
    for index, task_id in enumerate(spec["task_ids"]):
        body, key = build_fixture(task_seed(seed, index), args.defects)
        (out / f"{task_id}.py").write_text(body, encoding="utf-8")
        (out / f"{task_id}.key.json").write_text(
            json.dumps(key, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        keys.append(key)
    spec["task_overlap"] = task_overlap(keys)
    results = out / "results.json"
    if results.exists() and not args.force:
        print(f"error: {results} ya existe; usa --force para sobrescribirlo")
        return 2
    results.write_text(
        json.dumps(skeleton(spec), indent=2, ensure_ascii=False), encoding="utf-8"
    )

    res = spec["resolution"]
    overlap = spec["task_overlap"]
    print(f"duelo de arnés · {spec['model']}")
    print(f"  brazos              {' vs '.join(spec['harnesses'])}")
    print(f"  tareas              {', '.join(spec['task_ids'])}")
    print(f"  defectos por tarea  {spec['defects_per_task']}")
    print(f"  intentos totales    {spec['total_trials']}"
          f" ({spec['trials_per_arm_and_task']} por brazo y tarea)")
    print(f"  salto del juez      {res['step_per_trial']:.4f} por intento, "
          f"{res['step_of_arm_mean']:.4f} en la media del brazo "
          f"({res['trials_per_arm']} intentos)")
    print(f"  recargo a medir     {res['margin_under_test']:.4f} "
          f"-> {'distinguible' if res['arm_mean_resolves_margin'] else 'NO distinguible'}")
    print(f"  solapamiento        {overlap['shared_count']}/{spec['defects_per_task']} "
          f"defectos comunes entre tareas; {overlap['distinct_total']} distintos en total")
    if overlap["fully_overlapping"]:
        print("  AVISO: las tareas son el mismo conjunto barajado. No son dos tareas:")
        print("         baja --defects para que el generador muestree conjuntos distintos.")
    print(f"\n  material            {out}")
    print(f"  esqueleto           {results}")
    print("\n  Las claves *.key.json NO se entregan al modelo auditado.")
    print("  Los dos brazos se ejecutan en SESIONES SEPARADAS: si el segundo ve el")
    print("  primero, el duelo mide memoria y no arnés. No hay test que lo compruebe.")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    try:
        payload = json.loads(Path(args.results).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}")
        return 2
    problems = check_design(payload)
    if problems:
        print("el duelo NO puede medir el efecto del arnés:")
        for problem in problems:
            print(f"  · {problem}")
        return 1
    print("diseño conforme: los brazos son comparables.")
    print("siguiente paso: python tools/benchmark_score.py "
          f"{args.results}  -> sección `harness_effects`")
    return 0


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = command.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="genera fixtures, claves y esqueleto")
    plan.add_argument("--model", required=True, help="un solo modelo: es un duelo contra sí mismo")
    plan.add_argument("--harness", action="append", required=True, help="repetir por brazo")
    plan.add_argument("--seed", type=int, required=True)
    plan.add_argument("--tasks", type=int, default=DEFAULT_TASKS)
    plan.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    plan.add_argument("--defects", type=int, default=DEFAULT_DEFECTS)
    plan.add_argument("--out", help="carpeta de salida (por defecto build/duels/<seed>)")
    plan.add_argument("--force", action="store_true", help="sobrescribe un esqueleto existente")
    plan.add_argument("--disjoint", action="store_true",
                      help="busca la primera semilla con tareas sin defectos comunes")
    plan.set_defaults(func=_cmd_plan)

    check = sub.add_parser("check", help="valida el diseño del duelo")
    check.add_argument("results")
    check.set_defaults(func=_cmd_check)
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
