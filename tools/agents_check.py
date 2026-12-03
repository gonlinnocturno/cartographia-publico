#!/usr/bin/env python
"""¿Qué están haciendo los demás agentes? Se ejecuta antes de abrir un PR.

    .venv/bin/python tools/agents_check.py
    .venv/bin/python tools/agents_check.py --json

Regla del usuario (2026-08-09): **cada vez que se abre un PR o se detectan
cambios en git, hay que comprobar a los demás agentes.** Esto lo hace en un
comando, y existe porque hacerlo a mano sale mal.

**El error que motivó la herramienta.** Comparar la rama con `git diff main HEAD`
—dos puntos— incluye todo lo que `main` ganó *después* de la bifurcación, así que
la salida atribuye a tu rama ficheros que no has tocado. La primera comprobación
manual de esta sesión reportó **13 colisiones con Sol; las reales eran 3**. Aquí
se usa siempre la base de fusión (`main...rama`), igual que GitHub.

Distingue dos cosas que no se deben leer igual:

- **Colisión de coordinación** — `CHANGELOG.md`, `docs/ROADMAP.md`,
  `docs/TRASPASOS.md`. Son ficheros *append-only* que todo agente toca en cada
  sesión: colisionar ahí es lo normal y se resuelve rebasando. Avisar de ellas
  como si fueran un problema haría que nadie leyera el aviso.
- **Colisión de código** — cualquier otra cosa. Ahí sí hay dos agentes editando
  lo mismo, y conviene hablarlo antes de seguir.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent

#: Ficheros que todo agente toca por protocolo. Colisionar aquí es esperado.
COORDINATION_FILES = frozenset({
    "CHANGELOG.md",
    "docs/ROADMAP.md",
    "docs/TRASPASOS.md",
})

#: Horas de inactividad a partir de las cuales una rama se considera dormida.
#:
#: Doce, no cuarenta y ocho, y el motivo es medido: con 48 h la salida incluía
#: seis ramas mías de hace 26–46 horas cuyo trabajo llevaba fusionado desde
#: entonces, y una llegó a inventar una colisión de código. No se detectan por el
#: diff —la fusión con squash cambia el parche, así que la rama sigue "por
#: delante"— pero sí por el reloj: nadie las ha tocado en dos días.
#:
#: **Límite honesto:** esto responde "quién ha empujado hace poco", no "quién
#: tiene un PR abierto". Lo segundo solo lo sabe GitHub, y esta herramienta no lo
#: consulta a propósito: debe funcionar sin red y sin credenciales. Al abrir un
#: PR hay que mirar además los PR abiertos.
ACTIVE_HOURS = 12


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO, capture_output=True, text=True, check=False
    )
    return result.stdout.strip()


def remote_branches(base: str) -> list[dict[str, Any]]:
    """Ramas remotas con su posición respecto a `base` y su última actividad."""
    raw = git("for-each-ref", "--format=%(refname:short)%09%(authorname)%09%(committerdate:iso8601)",
              "refs/remotes/origin")
    branches = []
    now = datetime.now(timezone.utc)
    for line in raw.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        name, author, when = parts
        if name.endswith("/HEAD") or name == base:
            continue
        try:
            stamp = datetime.fromisoformat(when)
        except ValueError:
            continue
        ahead = git("rev-list", "--count", f"{base}..{name}")
        behind = git("rev-list", "--count", f"{name}..{base}")
        hours = (now - stamp.astimezone(timezone.utc)).total_seconds() / 3600.0
        # Una rama fusionada con squash sigue contando commits "por delante",
        # porque el SHA cambió aunque el contenido ya esté en la base. Sin este
        # filtro, ramas muertas aparecen como activas y llegan a inventar
        # colisiones: la primera versión de esta herramienta señaló
        # `docs/README.md` como conflicto con una rama mía de hace 34 horas cuyo
        # contenido llevaba fusionado desde entonces.
        merged = already_merged(base, name)
        branches.append({
            "branch": name,
            "author": author,
            "hours_since_commit": round(hours, 1),
            "ahead": int(ahead or 0),
            "behind": int(behind or 0),
            "content_merged": merged,
            "active": hours <= ACTIVE_HOURS and int(ahead or 0) > 0 and not merged,
        })
    return sorted(branches, key=lambda item: item["hours_since_commit"])


def changed_files(base: str, ref: str) -> set[str]:
    """Ficheros de `ref` **desde la base de fusión**, nunca con dos puntos."""
    raw = git("diff", "--name-only", f"{base}...{ref}")
    return {line for line in raw.splitlines() if line}


def collisions(mine: set[str], theirs: set[str]) -> dict[str, list[str]]:
    shared = mine & theirs
    return {
        "coordination": sorted(shared & COORDINATION_FILES),
        "code": sorted(shared - COORDINATION_FILES),
    }


def already_merged(base: str, ref: str) -> bool:
    """¿El contenido de `ref` ya está en `base`?

    Se compara **contenido**, no SHA: la fusión con squash cambia el SHA, así que
    `merge-base --is-ancestor` diría que no está cuando sí está. Esta sesión ya
    se confundió con eso una vez.
    """
    result = subprocess.run(
        ["git", "diff", "--quiet", f"{base}...{ref}"], cwd=REPO, check=False
    )
    return result.returncode == 0


def survey(base: str = "origin/main", ref: str = "HEAD") -> dict[str, Any]:
    mine = changed_files(base, ref)
    branches = remote_branches(base)
    current = git("rev-parse", "--abbrev-ref", "HEAD")
    findings = []
    for branch in branches:
        if not branch["active"] or branch["branch"].endswith(current):
            continue
        overlap = collisions(mine, changed_files(base, branch["branch"]))
        if overlap["coordination"] or overlap["code"]:
            findings.append({**branch, **overlap})
    return {
        "schema": "cartographia.agents-check/1",
        "base": base,
        "current_branch": current,
        "my_files": sorted(mine),
        "behind_base": int(git("rev-list", "--count", f"{ref}..{base}") or 0),
        "content_already_in_base": already_merged(base, ref),
        "branches": branches,
        "collisions": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--no-fetch", action="store_true",
                        help="no actualiza las referencias remotas antes de mirar")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not args.no_fetch:
        git("fetch", "origin", "--prune", "--quiet")
    data = survey(args.base, args.ref)

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    print(f"rama actual: {data['current_branch']}  ·  base: {data['base']}")
    if data["content_already_in_base"]:
        print("  · tu contenido YA está en la base: no hay nada que abrir")
    if data["behind_base"]:
        print(f"  · vas {data['behind_base']} commit(s) por detrás de la base; "
              "rebasa antes de abrir el PR")
    print(f"  · tu rama toca {len(data['my_files'])} fichero(s)")

    active = [b for b in data["branches"] if b["active"]]
    dormant = [b for b in data["branches"] if not b["active"]]
    merged = sum(1 for b in dormant if b["content_merged"])
    print(f"\nramas activas de otros agentes (últimas {ACTIVE_HOURS} h): {len(active)}"
          f"   [{merged} ya fusionadas y {len(dormant) - merged} dormidas, omitidas]")
    for branch in active:
        print(f"  {branch['branch']:<46} {branch['author']:<16} "
              f"hace {branch['hours_since_commit']:>5.1f} h  +{branch['ahead']}")

    if not data["collisions"]:
        print("\nsin ficheros compartidos con ninguna rama activa")
        return 0

    print("\ncoincidencias:")
    code_conflict = False
    for item in data["collisions"]:
        print(f"  {item['branch']} ({item['author']}, hace {item['hours_since_commit']} h)")
        for path in item["coordination"]:
            print(f"    · {path}  [coordinación: esperado, se resuelve rebasando]")
        for path in item["code"]:
            code_conflict = True
            print(f"    · {path}  [CÓDIGO: dos agentes editando lo mismo]")
    if code_conflict:
        print("\nHay colisión de código. Habla con el otro agente antes de seguir.")
        return 1
    print("\nSolo colisiones de coordinación. Rebasa y adelante.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
