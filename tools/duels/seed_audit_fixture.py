#!/usr/bin/env python
"""Genera un fixture de auditoría NUEVO por duelo, con clave de respuestas.

Por qué existe: `tools/duels/audit_target.py` está versionado desde el
2026-07-24. Cualquier modelo que haya leído el repo —o cualquier sesión que ya
lo auditara— parte con ventaja, y su resultado deja de medir capacidad. Es el
problema de contaminación que llevó a OpenAI a recomendar SWE-Bench Pro sobre
SWE-Bench Verified, y que SWE-rebench aborda con recolección automática y
evaluación descontaminada.

    python tools/duels/seed_audit_fixture.py --seed 4711 --defects 7 \\
        --out build/duels/audit_4711.py --key build/duels/audit_4711.key.json

El fixture se entrega al modelo; la clave **no**. `build/` está en `.gitignore`,
así que ninguna de las dos cosas se versiona: cada duelo usa una semilla nueva.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

# Cada defecto: lógica plantada, sintaxis válida, y una sonda que lo demuestra.
# El campo `probe` es el caso mínimo que un auditor debería reportar.
DEFECTS: tuple[dict[str, str], ...] = (
    {
        "id": "off_by_one_range",
        "code": '''def collect(paths):
    results = []
    for index in range(len(paths) + 1):
        results.append(paths[index])
    return results''',
        "defect": "range(len(paths) + 1) accede a paths[len(paths)]",
        "probe": "collect(['a']) -> IndexError",
    },
    {
        "id": "or_instead_of_and",
        "code": '''def is_printable(report):
    # "imprimible" = estanco Y una sola componente
    return report["watertight"] or report["components"] == 1''',
        "defect": "usa `or` donde el contrato exige `and`",
        "probe": "is_printable({'watertight': True, 'components': 5}) -> True (incorrecto)",
    },
    {
        "id": "reversed_top_n",
        "code": '''def largest_n(values, n):
    # devolver los n valores MAYORES
    return sorted(values)[:n]''',
        "defect": "ordena ascendente y toma los primeros: devuelve los menores",
        "probe": "largest_n([1, 9, 3], 2) -> [1, 3]",
    },
    {
        "id": "division_without_guard",
        "code": '''def percentage(part, whole):
    return part / whole * 100''',
        "defect": "no trata whole == 0",
        "probe": "percentage(1, 0) -> ZeroDivisionError",
    },
    {
        "id": "swapped_clamp",
        "code": '''def clamp_mm(value, low, high):
    # limitar value al rango [low, high]
    if value < low:
        return high
    if value > high:
        return low
    return value''',
        "defect": "las ramas devuelven el extremo opuesto",
        "probe": "clamp_mm(-1, 0, 10) -> 10 (debería ser 0)",
    },
    {
        "id": "mutated_default_arg",
        "code": '''def register_bit(name, seen=[]):
    seen.append(name)
    return len(seen)''',
        "defect": "argumento por defecto mutable que SÍ se muta: estado compartido entre llamadas",
        "probe": "register_bit('a'); register_bit('b') -> 2 en lugar de 1",
    },
    {
        "id": "identity_instead_of_equality",
        "code": '''def matches_target(count, target):
    return count is target''',
        "defect": "compara identidad en lugar de valor: falla fuera del rango de enteros internados",
        "probe": "matches_target(1000, 1000) -> False en muchos intérpretes",
    },
    {
        "id": "float_equality",
        "code": '''def at_target_scale(value_mm, target_mm):
    return value_mm == target_mm''',
        "defect": "igualdad exacta entre flotantes tras aritmética",
        "probe": "at_target_scale(0.1 + 0.2, 0.3) -> False",
    },
    {
        "id": "early_return_in_loop",
        "code": '''def all_watertight(reports):
    for report in reports:
        if report["watertight"]:
            return True
        return False
    return True''',
        "defect": "el return False está dentro del bucle: solo mira el primer elemento",
        "probe": "all_watertight([{'watertight': True}, {'watertight': False}]) -> True",
    },
    {
        "id": "swallowed_exception",
        "code": '''def load_volume(path, loader):
    try:
        return loader(path)
    except Exception:
        return 0.0''',
        "defect": "silencia cualquier fallo y devuelve 0.0: un error de carga se confunde con volumen nulo",
        "probe": "un STL corrupto se reporta como volumen 0.0 sin avisar",
    },
    {
        "id": "mean_of_empty",
        "code": '''def average_volume(volumes):
    total = 0
    for volume in volumes:
        total += volume
    return total / len(volumes)''',
        "defect": "divide por len() sin tratar la colección vacía",
        "probe": "average_volume([]) -> ZeroDivisionError",
    },
    {
        "id": "inverted_threshold",
        "code": '''def within_budget(triangles, budget):
    return triangles >= budget''',
        "defect": "comparación invertida: acepta justo lo que debería rechazar",
        "probe": "within_budget(700000, 600000) -> True",
    },
)

HEADER = '''"""FIXTURE DE BENCHMARK — categoría C (auditoría). GENERADO, NO EDITAR.

Semilla: {seed}. Defectos plantados: {count}.

Contiene defectos de LÓGICA a propósito: la sintaxis es válida, compila y ningún
test lo importa, así el gate sigue verde. La clave de respuestas se genera aparte
y no se entrega al modelo auditado. No lo uses en producción.
"""
from __future__ import annotations

'''


def build(seed: int, count: int) -> tuple[str, dict[str, object]]:
    """Elige `count` defectos de forma determinista y devuelve (módulo, clave)."""
    if not 1 <= count <= len(DEFECTS):
        raise ValueError(f"defects debe estar entre 1 y {len(DEFECTS)}")
    rng = random.Random(seed)
    chosen = rng.sample(sorted(DEFECTS, key=lambda item: item["id"]), count)
    rng.shuffle(chosen)

    body = HEADER.format(seed=seed, count=count)
    body += "\n\n".join(item["code"] for item in chosen) + "\n"
    key = {
        "schema": "cartographia.audit-fixture-key/1",
        "seed": seed,
        "seeded_defects": count,
        "defects": [
            {"id": item["id"], "defect": item["defect"], "probe": item["probe"]}
            for item in chosen
        ],
    }
    return body, key


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Genera un fixture de auditoría descontaminado y su clave."
    )
    command.add_argument("--seed", type=int, required=True)
    command.add_argument("--defects", type=int, default=7)
    command.add_argument("--out", type=Path, required=True, help="módulo para el auditado")
    command.add_argument("--key", type=Path, required=True, help="clave; NO entregar")
    command.add_argument("--list", action="store_true", help="lista el catálogo y sale")
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.list:
        for item in sorted(DEFECTS, key=lambda entry: entry["id"]):
            print(f"{item['id']:<32}{item['defect']}")
        return 0
    try:
        body, key = build(args.seed, args.defects)
    except ValueError as exc:
        print(f"error: {exc}")
        return 2
    for path in (args.out, args.key):
        path.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(body, encoding="utf-8")
    args.key.write_text(json.dumps(key, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"fixture: {args.out} ({args.defects} defectos, semilla {args.seed})")
    print(f"clave:   {args.key}  <- NO se entrega al modelo auditado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
