#!/usr/bin/env python
"""Detecta efectos laterales huérfanos de agentes y declara qué los deshace.

En el patrón *saga*, cada acción con efecto lateral tiene una acción que la
compensa; si la secuencia falla, las compensaciones se ejecutan en orden
inverso. Aquí no hay transacciones distribuidas, pero sí el mismo problema: un
agente que falla a mitad deja rastro que nadie limpia.

Estado antes de esta herramienta:

| Efecto lateral | Qué lo deshacía |
|---|---|
| Trabajo del orquestador a medias | `JobStore.recover_inflight()` |
| Permiso de tarea sin renovar | `tools/task_claim.py --reap` |
| Rama empujada y abandonada | nada |
| Worktree creado y huérfano | nada |
| Fixture de duelo sin registrar | nada |

    python tools/agent_compensate.py              # detectar e informar
    python tools/agent_compensate.py --json

**Detecta, no ejecuta.** Cada hallazgo trae el comando exacto que lo compensa,
para que lo revise una persona. Borrar ramas o worktrees por iniciativa propia
es justo el tipo de acción que un agente no debería tomar solo: si el detector
se equivoca, la compensación destruye trabajo real.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
STALE_BRANCH_DAYS = 14


@dataclass
class Finding:
    kind: str
    subject: str
    detail: str
    compensation: str
    severity: str = "aviso"

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind, "subject": self.subject, "detail": self.detail,
            "compensation": self.compensation, "severity": self.severity,
        }


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": "cartographia.agent-compensation/1",
            "findings": [item.as_dict() for item in self.findings],
            "skipped": self.skipped,
        }


def _git(*args: str, repo: Path = REPO) -> str | None:
    """Devuelve la salida, o None si git no está disponible o el comando falla."""
    try:
        result = subprocess.run(["git", *args], cwd=repo, check=False,
                                capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def find_expired_claims(now: float | None = None, repo: Path = REPO) -> list[Finding]:
    """Permisos caducados: un agente empezó una tarea y no volvió."""
    import sys
    sys.path.insert(0, str(repo / "tools"))
    from task_claim import CLAIMS_DIR, Claim  # noqa: PLC0415

    moment = time.time() if now is None else now
    claims_dir = repo / CLAIMS_DIR.relative_to(REPO) if repo != REPO else CLAIMS_DIR
    if not claims_dir.is_dir():
        return []
    findings: list[Finding] = []
    for path in sorted(claims_dir.glob("*.json")):
        try:
            claim = Claim.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except Exception:  # un permiso ilegible es en sí un hallazgo
            findings.append(Finding(
                "claim_ilegible", path.name, "el fichero de permiso no se puede leer",
                f"revisar y borrar a mano: {path}", "atención",
            ))
            continue
        if claim.is_expired(moment):
            elapsed = int(moment - claim.expires_at())
            findings.append(Finding(
                "claim_caducado", claim.task_id,
                f"{claim.agent} lo tomó y no renovó; caducó hace {elapsed} s",
                "python tools/task_claim.py --reap",
                "atención" if elapsed > 86400 else "aviso",
            ))
    return findings


def find_orphan_worktrees(repo: Path = REPO) -> tuple[list[Finding], list[str]]:
    """Worktrees registrados cuyo directorio ya no existe."""
    listing = _git("worktree", "list", "--porcelain", repo=repo)
    if listing is None:
        return [], ["worktrees: git no disponible o sin worktrees"]
    findings: list[Finding] = []
    for block in listing.split("\n\n"):
        line = next((ln for ln in block.splitlines() if ln.startswith("worktree ")), None)
        if not line:
            continue
        path = Path(line.removeprefix("worktree ").strip())
        if path == repo:
            continue
        if not path.exists():
            findings.append(Finding(
                "worktree_huerfano", str(path),
                "registrado en git pero el directorio no existe",
                "git worktree prune", "aviso",
            ))
    return findings, []


def find_stale_branches(repo: Path = REPO, days: int = STALE_BRANCH_DAYS) -> tuple[list[Finding], list[str]]:
    """Ramas de agente sin actividad reciente y ya fusionadas o muy viejas."""
    default = "main"
    listing = _git("for-each-ref", "--format=%(refname:short)|%(committerdate:unix)",
                   "refs/heads/", repo=repo)
    if listing is None:
        return [], ["ramas: git no disponible"]
    merged = _git("branch", "--merged", default, "--format=%(refname:short)", repo=repo)
    merged_set = set(merged.splitlines()) if merged else set()
    # Nunca proponer borrar la rama en la que se está trabajando: una rama recién
    # creada aún no tiene commits propios, así que figura como "fusionada" y el
    # detector recomendaría destruir la sesión en curso.
    current = _git("rev-parse", "--abbrev-ref", "HEAD", repo=repo) or ""

    now = time.time()
    findings: list[Finding] = []
    for row in listing.splitlines():
        name, _, stamp = row.partition("|")
        if name in {default, current, ""} or not stamp.isdigit():
            continue
        age_days = (now - int(stamp)) / 86400
        if name in merged_set:
            findings.append(Finding(
                "rama_fusionada", name,
                "ya está fusionada en main; su trabajo está a salvo",
                f"git branch -d {name}", "aviso",
            ))
        elif age_days > days:
            findings.append(Finding(
                "rama_estancada", name,
                f"sin commits desde hace {int(age_days)} días y sin fusionar",
                f"revisar antes de borrar: git log {default}..{name}", "atención",
            ))
    return findings, []


def build_report(repo: Path = REPO, now: float | None = None) -> Report:
    report = Report()
    report.findings.extend(find_expired_claims(now, repo))
    for finder in (find_orphan_worktrees, find_stale_branches):
        findings, skipped = finder(repo)
        report.findings.extend(findings)
        report.skipped.extend(skipped)
    return report


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Detecta efectos laterales huérfanos de agentes."
    )
    command.add_argument("--json", action="store_true")
    command.add_argument(
        "--fail-on-finding", action="store_true",
        help="devuelve código 1 si hay hallazgos, para usarlo en un gate",
    )
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    report = build_report()

    if args.json:
        print(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    elif not report.findings:
        print("sin efectos laterales huérfanos")
        for note in report.skipped:
            print(f"  (omitido) {note}")
    else:
        print(f"{'tipo':<20}{'sujeto':<34}{'sev':<10}compensación")
        print("-" * 96)
        for item in report.findings:
            print(f"{item.kind:<20}{item.subject[:33]:<34}{item.severity:<10}{item.compensation}")
        print(f"\n{len(report.findings)} hallazgo(s). "
              "Ninguna compensación se ejecuta sola: revísalas antes de aplicarlas.")
        for note in report.skipped:
            print(f"  (omitido) {note}")

    return 1 if (args.fail_on_finding and report.findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
