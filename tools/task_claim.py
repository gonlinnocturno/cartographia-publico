#!/usr/bin/env python
"""Propiedad con caducidad sobre las tareas de la pizarra.

El problema que resuelve: `.agents/tasks/queue.json` declara qué tarea está
`ready`, pero **no dice quién la tiene tomada ni desde cuándo**. Dos agentes
pueden empezar la misma, y uno que abandone a mitad la deja en `ready` para
siempre sin que nadie se entere.

La solución es un permiso con caducidad (*lease*), no un candado permanente. Un
candado que no caduca convierte cualquier agente caído en un bloqueo eterno; un
permiso caduca solo, así que **el mismo mecanismo que evita colisiones detecta
al agente caído**. Es la semántica `one_for_one` de los árboles de supervisión
de Erlang/OTP —reiniciar solo lo que falló— aplicada a tareas de agente.

    python tools/task_claim.py --status
    python tools/task_claim.py --task roadmap-5.3 --agent sol-5.6 --acquire
    python tools/task_claim.py --task roadmap-5.3 --agent sol-5.6 --renew
    python tools/task_claim.py --task roadmap-5.3 --agent sol-5.6 --release
    python tools/task_claim.py --reap        # libera los permisos caducados

**Quién arbitra las carreras.** Este módulo decide con relojes y ficheros, pero
la exclusión real la da git: los permisos se versionan en `.agents/claims/`, y
si dos agentes intentan tomar la misma tarea, el segundo `push` es rechazado por
no ser fast-forward. No hace falta un servidor de bloqueos: ya teníais uno.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
CLAIMS_DIR = REPO / ".agents" / "claims"
DEFAULT_TTL_SECONDS = 3 * 60 * 60  # tres horas: una sesión larga sin renovar
SCHEMA = "cartographia.task-claim/1"


class ClaimError(ValueError):
    """El permiso no se puede tomar, renovar o liberar."""


@dataclass(frozen=True)
class Claim:
    schema: str
    task_id: str
    agent: str
    acquired_at: float
    renewed_at: float
    ttl_seconds: float
    note: str = ""

    def expires_at(self) -> float:
        return self.renewed_at + self.ttl_seconds

    def is_expired(self, now: float) -> bool:
        return now >= self.expires_at()

    def remaining(self, now: float) -> float:
        return max(0.0, self.expires_at() - now)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Claim":
        missing = {"task_id", "agent", "acquired_at", "renewed_at", "ttl_seconds"} - data.keys()
        if missing:
            raise ClaimError(f"permiso incompleto, faltan: {sorted(missing)}")
        ttl = float(data["ttl_seconds"])
        if ttl <= 0:
            raise ClaimError("ttl_seconds debe ser positivo")
        return Claim(
            schema=str(data.get("schema", SCHEMA)),
            task_id=str(data["task_id"]),
            agent=str(data["agent"]),
            acquired_at=float(data["acquired_at"]),
            renewed_at=float(data["renewed_at"]),
            ttl_seconds=ttl,
            note=str(data.get("note", "")),
        )


def claim_path(task_id: str, claims_dir: Path = CLAIMS_DIR) -> Path:
    if not task_id or "/" in task_id or "\\" in task_id or task_id.startswith("."):
        raise ClaimError(f"task_id inseguro: {task_id!r}")
    return claims_dir / f"{task_id}.json"


def read_claim(task_id: str, claims_dir: Path = CLAIMS_DIR) -> Claim | None:
    path = claim_path(task_id, claims_dir)
    if not path.is_file():
        return None
    try:
        return Claim.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, OSError) as exc:
        raise ClaimError(f"no se puede leer {path}: {exc}") from exc


def can_acquire(existing: Claim | None, agent: str, now: float) -> tuple[bool, str]:
    """¿Puede `agent` tomar la tarea? Devuelve (permitido, motivo)."""
    if existing is None:
        return True, "libre"
    if existing.agent == agent:
        return True, "ya era suyo: se renueva"
    if existing.is_expired(now):
        return True, (
            f"el permiso de {existing.agent} caducó hace "
            f"{int(now - existing.expires_at())} s"
        )
    return False, (
        f"lo tiene {existing.agent}, quedan {int(existing.remaining(now))} s"
    )


def acquire(task_id: str, agent: str, *, ttl_seconds: float = DEFAULT_TTL_SECONDS,
            note: str = "", now: float | None = None,
            claims_dir: Path = CLAIMS_DIR) -> Claim:
    moment = time.time() if now is None else now
    existing = read_claim(task_id, claims_dir)
    allowed, reason = can_acquire(existing, agent, moment)
    if not allowed:
        raise ClaimError(f"{task_id}: {reason}")
    acquired_at = existing.acquired_at if (existing and existing.agent == agent) else moment
    claim = Claim(SCHEMA, task_id, agent, acquired_at, moment, float(ttl_seconds), note)
    _write(claim, claims_dir)
    return claim


def renew(task_id: str, agent: str, *, now: float | None = None,
          claims_dir: Path = CLAIMS_DIR) -> Claim:
    moment = time.time() if now is None else now
    existing = read_claim(task_id, claims_dir)
    if existing is None:
        raise ClaimError(f"{task_id}: no hay permiso que renovar")
    if existing.agent != agent:
        raise ClaimError(f"{task_id}: el permiso es de {existing.agent}, no de {agent}")
    if existing.is_expired(moment):
        raise ClaimError(
            f"{task_id}: el permiso caducó; vuelve a tomarlo en vez de renovarlo"
        )
    claim = Claim(SCHEMA, task_id, agent, existing.acquired_at, moment,
                  existing.ttl_seconds, existing.note)
    _write(claim, claims_dir)
    return claim


def release(task_id: str, agent: str, *, claims_dir: Path = CLAIMS_DIR) -> bool:
    """Libera la tarea. Devuelve False si no había nada que liberar."""
    existing = read_claim(task_id, claims_dir)
    if existing is None:
        return False
    if existing.agent != agent:
        raise ClaimError(f"{task_id}: el permiso es de {existing.agent}, no de {agent}")
    claim_path(task_id, claims_dir).unlink()
    return True


def reap(now: float | None = None, claims_dir: Path = CLAIMS_DIR) -> list[Claim]:
    """Libera los permisos caducados. Es la parte de supervisión.

    Un permiso caducado significa que un agente empezó y no volvió. Liberarlo
    devuelve la tarea a la cola sin intervención humana.
    """
    moment = time.time() if now is None else now
    reaped: list[Claim] = []
    if not claims_dir.is_dir():
        return reaped
    for path in sorted(claims_dir.glob("*.json")):
        claim = Claim.from_dict(json.loads(path.read_text(encoding="utf-8")))
        if claim.is_expired(moment):
            path.unlink()
            reaped.append(claim)
    return reaped


def active_claims(now: float | None = None, claims_dir: Path = CLAIMS_DIR) -> list[Claim]:
    moment = time.time() if now is None else now
    if not claims_dir.is_dir():
        return []
    claims = [Claim.from_dict(json.loads(p.read_text(encoding="utf-8")))
              for p in sorted(claims_dir.glob("*.json"))]
    return [claim for claim in claims if not claim.is_expired(moment)]


def _write(claim: Claim, claims_dir: Path) -> None:
    claims_dir.mkdir(parents=True, exist_ok=True)
    payload = asdict(claim)
    claim_path(claim.task_id, claims_dir).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    command.add_argument("--task")
    command.add_argument("--agent")
    command.add_argument("--ttl", type=float, default=DEFAULT_TTL_SECONDS)
    command.add_argument("--note", default="")
    action = command.add_mutually_exclusive_group(required=True)
    action.add_argument("--acquire", action="store_true")
    action.add_argument("--renew", action="store_true")
    action.add_argument("--release", action="store_true")
    action.add_argument("--reap", action="store_true")
    action.add_argument("--status", action="store_true")
    command.add_argument("--json", action="store_true")
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    now = time.time()
    try:
        if args.status:
            claims = active_claims(now)
            if args.json:
                print(json.dumps({"active": [asdict(c) for c in claims]},
                                 indent=2, ensure_ascii=False))
            elif not claims:
                print("sin permisos activos: todas las tareas libres")
            else:
                for claim in claims:
                    print(f"{claim.task_id:<24}{claim.agent:<18}"
                          f"quedan {int(claim.remaining(now)):>6} s")
            return 0

        if args.reap:
            reaped = reap(now)
            for claim in reaped:
                print(f"liberado {claim.task_id} (era de {claim.agent}, caducado)")
            if not reaped:
                print("nada que liberar")
            return 0

        if not args.task or not args.agent:
            print("error: --task y --agent son obligatorios para esta acción")
            return 2

        if args.acquire:
            claim = acquire(args.task, args.agent, ttl_seconds=args.ttl, note=args.note)
            print(f"tomado {claim.task_id} por {claim.agent}, "
                  f"caduca en {int(claim.ttl_seconds)} s")
        elif args.renew:
            claim = renew(args.task, args.agent)
            print(f"renovado {claim.task_id}, caduca en {int(claim.ttl_seconds)} s")
        else:
            if release(args.task, args.agent):
                print(f"liberado {args.task}")
            else:
                print(f"{args.task} no estaba tomado")
        return 0
    except ClaimError as exc:
        print(f"error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
