"""Generate operational behavior profiles for AI model benchmarks.

This module is intentionally pure Python: no provider SDKs, no network calls,
and no dependency on Blender, Houdini or Unreal. It turns a model profile plus a
benchmark category into a concrete session policy and a pasteable prompt.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from typing import Iterable, Literal


CategoryId = Literal["A", "B", "C", "D", "E", "F", "G", "H", "I"]


@dataclass(frozen=True)
class Category:
    id: CategoryId
    name: str
    judge: str
    needs_repo: bool
    needs_shell: bool
    needs_dcc: bool
    output_kind: str


@dataclass(frozen=True)
class ModelProfile:
    id: str
    display_name: str
    provider: str
    surface: str
    status: str
    tools: tuple[str, ...]
    suffix: str
    privacy_tier: str
    notes: str


@dataclass(frozen=True)
class Behavior:
    id: str
    model: str
    category: str
    role: str
    can_execute: bool
    verification_required: bool
    allowed_scope: tuple[str, ...]
    start_commands: tuple[str, ...]
    close_commands: tuple[str, ...]
    forbidden: tuple[str, ...]
    output_contract: tuple[str, ...]
    prompt: str


CATEGORIES: dict[str, Category] = {
    "A": Category(
        "A",
        "Core Python and tests",
        "python tools/session_check.py",
        needs_repo=True,
        needs_shell=True,
        needs_dcc=False,
        output_kind="code, tests, metrics",
    ),
    "B": Category(
        "B",
        "DCC scripting",
        "real DCC run plus trimesh/score_bits",
        needs_repo=True,
        needs_shell=True,
        needs_dcc=True,
        output_kind="script, generated assets, measured report",
    ),
    "C": Category(
        "C",
        "Audit and verification",
        "confirmed real defects minus false positives",
        needs_repo=True,
        needs_shell=False,
        needs_dcc=False,
        output_kind="audit report",
    ),
    "D": Category(
        "D",
        "Cross-tool architecture",
        "human review plus fit with existing repo",
        needs_repo=True,
        needs_shell=False,
        needs_dcc=False,
        output_kind="architecture note",
    ),
    "E": Category(
        "E",
        "Bounded task speed",
        "wall-clock time to green gate",
        needs_repo=True,
        needs_shell=True,
        needs_dcc=False,
        output_kind="same as task plus timing evidence",
    ),
    "F": Category(
        "F",
        "Long-context project memory",
        "accurate recall of repo rules and latest handoff",
        needs_repo=True,
        needs_shell=False,
        needs_dcc=False,
        output_kind="state summary and next action",
    ),
    "G": Category(
        "G",
        "Asset and 3D pipeline",
        "watertight assets, dimensions, cleanup time, render evidence",
        needs_repo=True,
        needs_shell=True,
        needs_dcc=True,
        output_kind="asset, validation report, PNG evidence",
    ),
    "H": Category(
        "H",
        "Cost, privacy and locality",
        "documented cost, data path, local/API/cloud constraints",
        needs_repo=False,
        needs_shell=False,
        needs_dcc=False,
        output_kind="decision memo",
    ),
    "I": Category(
        "I",
        "DevSecOps and CI/CD",
        "CI workflow plus security scans and session gate",
        needs_repo=True,
        needs_shell=True,
        needs_dcc=False,
        output_kind="threat model, workflow changes, findings and gate evidence",
    ),
}


MODEL_REGISTRY: dict[str, ModelProfile] = {
    "sol-5.6": ModelProfile(
        "sol-5.6",
        "Sol 5.6",
        "OpenAI",
        "Codex CLI local",
        "retired",
        ("repo", "shell", "git", "python", "trimesh", "houdini", "blender", "unreal"),
        "sol",
        "local repo access; external model service",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "opus-4.8": ModelProfile(
        "opus-4.8",
        "Opus 4.8",
        "Anthropic",
        "Claude Code local",
        "retired",
        ("repo", "shell", "git", "python", "trimesh", "houdini", "blender", "unreal"),
        "opus",
        "local repo access when available; external model service",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "opus-5-phone": ModelProfile(
        "opus-5-phone",
        "Opus 5",
        "Anthropic",
        "Claude mobile",
        "phone_only",
        ("chat", "review", "vision_optional"),
        "opus5",
        "phone-only external chat; no local repo or DCC execution",
        "Temporary role: architecture and review only; no DCC verification.",
    ),
    "opus-5-desktop": ModelProfile(
        "opus-5-desktop",
        "Opus 5 Desktop",
        "Anthropic",
        "Claude Code desktop local",
        "retired",
        ("repo", "shell", "git", "python", "trimesh", "houdini", "blender", "unreal"),
        "opus5desktop",
        "local repo and DCC access when activated; external model service",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "opus-5-cloud": ModelProfile(
        "opus-5-cloud",
        "Opus 5 (Claude Code en la nube)",
        "Anthropic",
        "Claude Code en la nube",
        "retired",
        ("repo", "shell", "git", "python", "trimesh"),
        "opus5cloud",
        "repo clonado en contenedor efimero; sin assets propietarios locales",
        "Retired from the active flow (ADR-0014): a cloud shell has no tools/guard_writer.py "
        "hook, so it cannot be a writer; kept for benchmark history.",
    ),
    "claude-coordinator": ModelProfile(
        "claude-coordinator",
        "Claude coordinator",
        "Anthropic",
        "Claude Code local (main session)",
        "online",
        ("repo", "shell", "git", "python", "trimesh", "github"),
        "coordinator",
        "local repo access; external model service",
        "Technical coordinator (ADR-0014): turns goals into bounded tasks, delegates, "
        "runs the judges, integrates, opens the single integration PR. DCC is not "
        "listed because it is verified per task, not assumed.",
    ),
    "claude-core-implementer": ModelProfile(
        "claude-core-implementer",
        "Claude core implementer",
        "Anthropic",
        "Claude Code subagent (.claude/agents/core-implementer.md)",
        "online",
        ("repo", "shell", "git", "python", "trimesh"),
        "coreimpl",
        "own worktree only; external model service",
        "Bounded writer for Python core, recipes, geometry, determinism and tests. "
        "Commits on its task branch; the coordinator pushes and integrates.",
    ),
    "claude-studio-implementer": ModelProfile(
        "claude-studio-implementer",
        "Claude Studio implementer",
        "Anthropic",
        "Claude Code subagent (.claude/agents/studio-implementer.md)",
        "online",
        ("repo", "shell", "git", "python", "trimesh"),
        "studioimpl",
        "own worktree only; external model service",
        "Bounded writer for orchestrator/Studio backend, UI and their tests. "
        "Commits on its task branch; the coordinator pushes and integrates.",
    ),
    "claude-dcc-specialist": ModelProfile(
        "claude-dcc-specialist",
        "Claude DCC specialist",
        "Anthropic",
        "Claude Code subagent (.claude/agents/dcc-specialist.md)",
        "standby",
        ("repo", "shell", "git", "python", "trimesh", "houdini", "blender", "unreal"),
        "dccspec",
        "own worktree only; external model service",
        "Standby until a session proves Blender/Houdini/Unreal on this machine "
        "with executed evidence; then move to online. DCC validation stays pending "
        "until then.",
    ),
    "claude-quality-reviewer": ModelProfile(
        "claude-quality-reviewer",
        "Claude quality reviewer",
        "Anthropic",
        "Claude Code subagent (.claude/agents/quality-reviewer.md)",
        "online_readonly",
        ("repo_read", "grep", "glob"),
        "qreview",
        "read-only repo access; no shell, no write",
        "Independent review by another Claude instance. It complements the "
        "deterministic judges and is never described as another provider's review.",
    ),
    "claude-devsecops": ModelProfile(
        "claude-devsecops",
        "Claude DevSecOps guardian",
        "Anthropic",
        "Claude Code subagent (.claude/agents/devsecops-guardian.md)",
        "online_readonly",
        ("repo_read", "grep", "glob"),
        "devsecops",
        "solo lectura del repo; sin shell, sin escritura, sin servicios externos",
        "Auditor DevSecOps asignado del proyecto (2026-08-07). Arranca por su "
        "cuenta y emite auditorias; nunca fusiona, despliega ni relaja un gate. "
        "Los escaneres deterministas los ejecuta el coordinador o la CI.",
    ),
    "sonnet": ModelProfile(
        "sonnet",
        "Claude Sonnet",
        "Anthropic",
        "Claude Code or API",
        "candidate",
        ("repo_optional", "shell_optional", "git_optional"),
        "sonnet",
        "depends on selected surface",
        "Register exact version and tool access before judging.",
    ),
    "kimi": ModelProfile(
        "kimi",
        "Kimi",
        "Moonshot AI",
        "API or local wrapper",
        "retired",
        ("api", "long_context", "code"),
        "kimi",
        "external API unless self-hosted",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "deepseek": ModelProfile(
        "deepseek",
        "DeepSeek",
        "DeepSeek",
        "API or local wrapper",
        "retired",
        ("api", "long_context", "code"),
        "deepseek",
        "external API unless self-hosted",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "qwen": ModelProfile(
        "qwen",
        "Qwen Coder",
        "Alibaba",
        "local or API",
        "retired",
        ("api", "local_optional", "code"),
        "qwen",
        "can be local depending on weights and hardware",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "glm": ModelProfile(
        "glm",
        "GLM",
        "Zhipu AI",
        "local or API",
        "retired",
        ("api", "local_optional", "code"),
        "glm",
        "can be local depending on weights and hardware",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "grok-headless": ModelProfile(
        "grok-headless",
        "Grok (CLI headless en Codex)",
        "xAI",
        "Codex CLI headless",
        "retired",
        ("api", "code"),
        "grok",
        "integracion del usuario en Codex; puede enviar contexto a la API de xAI",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "grok": ModelProfile(
        "grok",
        "Grok",
        "xAI",
        "cloud or API",
        "retired",
        ("api", "code"),
        "grok",
        "external API/cloud",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "grok-build-cli": ModelProfile(
        "grok-build-cli",
        "Grok Build CLI 0.2.118",
        "xAI",
        "Grok Build CLI",
        "retired",
        ("repo", "shell", "git", "python", "code", "api"),
        "grok-build-cli",
        "external model service with local CLI tools",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
    "mistral": ModelProfile(
        "mistral",
        "Mistral coding model",
        "Mistral AI",
        "local or API",
        "retired",
        ("api", "local_optional", "code"),
        "mistral",
        "can be local depending on model/license",
        "Retired from the active flow (ADR-0014); kept for benchmark history.",
    ),
}


COMMON_FORBIDDEN = (
    "Do not claim execution unless the command was actually run.",
    "Do not replace printable detail with materials, normals or bump maps.",
    "Do not mix DCC adapter changes with core Python changes in one commit.",
    "Do not inspect a competing model output during a duel.",
    "Do not print, commit or copy API keys, tokens or other secrets into logs.",
)


# Escritores subagente: confirman en su rama y devuelven el SHA. Solo el
# coordinador empuja, abre el PR de integración y arma el auto-merge.
SUBAGENT_WRITERS = frozenset(
    {"claude-core-implementer", "claude-studio-implementer", "claude-dcc-specialist"}
)


def _has(profile: ModelProfile, *tools: str) -> bool:
    available = set(profile.tools)
    return all(tool in available for tool in tools)


def _can_execute(profile: ModelProfile, category: Category) -> bool:
    # Lista de permitidos, no de excluidos: solo `online` acredita acceso real.
    # Una lista de excluidos deja pasar estados nuevos o olvidados (`candidate`,
    # `phone_only`) y reabre el defecto de 2026-07-26: can_execute=true con cero
    # comandos y un prompt que ordena ejecutar el gate (viola COMMON_FORBIDDEN).
    if profile.status != "online":
        return False
    # CI/CD, dependencias, permisos de agentes y release: audita el guardian y
    # aplica el coordinador. Un escritor subagente no los toma (ADR-0014).
    if category.id == "I" and profile.id in SUBAGENT_WRITERS:
        return False
    if category.needs_repo and not ("repo" in profile.tools or "repo_optional" in profile.tools):
        return False
    if category.needs_shell and not ("shell" in profile.tools or "shell_optional" in profile.tools):
        return False
    if category.needs_dcc and not all(tool in profile.tools for tool in ("houdini", "blender")):
        return False
    return True


def _role(profile: ModelProfile, category: Category, can_execute: bool) -> str:
    if profile.status == "retired":
        return "retired_historical"
    if profile.status == "standby":
        return "standby_pending"
    if profile.status == "offline":
        return "offline_pending"
    if profile.status == "planned":
        return "planned_desktop_integrator_pending"
    if profile.status == "phone_only":
        if category.needs_dcc:
            return "dcc_concept_only_needs_local_verifier"
        if category.id in {"D", "F", "H"}:
            return "phone_architect_review_only"
        return "phone_review_only_needs_local_verifier"
    if profile.status == "online_readonly":
        # Auditor permanente: arranca solo, pero sin shell no ejecuta jueces, y
        # jamas fusiona ni despliega. La falta de ejecucion es el control, no
        # una carencia que haya que suplir dandole mas permisos.
        if profile.id == "claude-devsecops":
            return "devsecops_guardian_readonly" if category.id == "I" else "readonly_auditor"
        return "readonly_reviewer"
    if not can_execute:
        if category.needs_dcc:
            return "dcc_design_only_needs_local_verifier"
        if category.needs_shell:
            return "draft_only_needs_local_verifier"
        return "review_only"
    if category.id == "A":
        return "core_implementer"
    if category.id == "B":
        return "dcc_builder_verifier"
    if category.id == "C":
        return "auditor"
    if category.id == "D":
        return "architect"
    if category.id == "E":
        return "speed_runner"
    if category.id == "F":
        return "context_reader"
    if category.id == "G":
        return "asset_pipeline_runner"
    if category.id == "I":
        return "devsecops_guardian"
    return "cost_privacy_assessor"


def _allowed_scope(category: Category, can_execute: bool, writer: bool = False) -> tuple[str, ...]:
    if not can_execute:
        return ("provided context", "docs excerpts", "suggested patch only")
    if writer:
        # CHANGELOG/ROADMAP/TRASPASOS belong to the coordinator; the guard also
        # blocks the permission/CI/gate surface (tools/guard_writer.py).
        if category.id in {"B", "G"}:
            return ("tools/", "assets/masters/", "tests/", "docs/")
        return ("src/", "tests/", "tools/", "docs/")
    if category.id in {"A", "E"}:
        return ("src/", "tests/", "tools/", "docs/", "CHANGELOG.md")
    if category.id in {"B", "G"}:
        return ("tools/", "assets/masters/", "build/", "docs/", "CHANGELOG.md")
    if category.id == "I":
        return (
            ".github/",
            ".claude/agents/",
            "tools/",
            "tests/",
            "docs/",
            "pyproject.toml",
            "requirements.txt",
            "CHANGELOG.md",
        )
    return ("docs/", "tools/", "tests/", "CHANGELOG.md")


def _commands(profile: ModelProfile, category: Category, can_execute: bool) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if not can_execute or not _has(profile, "repo", "shell", "git"):
        return (), ()
    start = (
        "git pull --rebase origin main",
        "python tools/session_check.py --geometry",
    )
    gate = "python tools/session_check.py --geometry"
    if profile.id in SUBAGENT_WRITERS:
        # The writer's worktree is cut from the coordinator's base commit: it must
        # not pull, and its shell (tools/guard_writer.py) runs only local checks.
        start = ("git status --short --branch",)
        gate = "python -m compileall -q src tests tools"
    dcc = "run the declared DCC command and record version/time"
    security = "run every available security judge and record skipped tools explicitly"
    if profile.id in SUBAGENT_WRITERS:
        # Writers hand back commits; the coordinator is the only one that pushes,
        # opens the integration PR and arms auto-merge (separation of duties).
        close = [gate, "python -m unittest discover -s tests (the coordinator runs the full session gate)"]
        if category.id == "I":
            close.append(security)
        if category.needs_dcc:
            close.append(dcc)
        close.extend(
            (
                "git status --short --branch",
                "commit on the task branch and report the commit SHA; do not push, open a PR, "
                "delete branches or worktrees or force-push; do not deploy or merge autonomously",
            )
        )
        return start, tuple(close)
    integrate = (
        "open or update a pull request against main and arm auto-merge on it; "
        "never push to protected main, bypass protections or force-push"
    )
    if category.id == "I":
        close = (
            gate,
            security,
            "git diff --check",
            "git status --short --branch",
            "open or update a reviewable PR once the guardian audit is recorded; the CI gate "
            "merges it, so do not deploy or merge autonomously",
        )
    elif category.needs_dcc:
        close = (gate, dcc, "git status --short --branch", "git push origin HEAD", integrate)
    else:
        close = (gate, "git status --short --branch", "git push origin HEAD", integrate)
    return start, close


def _output_contract(category: Category, can_execute: bool) -> tuple[str, ...]:
    if not can_execute:
        if category.id == "I":
            return (
                "State that this reviewer ran no scanner or test; the lead or CI must run them.",
                "Return findings ordered by severity, each with file:line evidence, impact and the smallest remediation.",
                "Separate an observed vulnerability from a hardening recommendation.",
                "Never print secret values; report present, missing or needs-rotation only.",
                "Hand remediation to the lead on a dedicated branch; merge happens only through the CI gate (gate and security), never by this reviewer, and release needs explicit user authorization.",
            )
        return (
            "State that the model did not execute locally.",
            "Return a proposed patch, review notes or design note only.",
            "Mark the ledger result as pending local verification.",
        )
    base = (
        "Record exact commands and measured results.",
        "Update the benchmark ledger row.",
        "Add a handoff block when the repo changed.",
    )
    if category.needs_dcc:
        return base + (
            "Include DCC version, runtime, STL count and trimesh metrics.",
            "Include PNG/render evidence when visual quality is judged.",
        )
    return base


def behavior_for(model_id: str, category_id: str) -> Behavior:
    model_key = str(model_id).strip().lower()
    try:
        profile = MODEL_REGISTRY[model_key]
    except KeyError as exc:
        known = ", ".join(sorted(MODEL_REGISTRY))
        raise ValueError(f"Unknown model '{model_id}'. Known models: {known}") from exc
    category_key = str(category_id).strip().upper()
    try:
        category = CATEGORIES[category_key]
    except KeyError as exc:
        known = ", ".join(sorted(CATEGORIES))
        raise ValueError(f"Unknown category '{category_id}'. Known categories: {known}") from exc

    can_execute = _can_execute(profile, category)
    role = _role(profile, category, can_execute)
    start, close = _commands(profile, category, can_execute)
    behavior_id = f"{profile.suffix}_{category.id.lower()}_{role}"
    prompt = _prompt(profile, category, role, can_execute)
    return Behavior(
        id=behavior_id,
        model=profile.display_name,
        category=f"{category.id}: {category.name}",
        role=role,
        can_execute=can_execute,
        verification_required=not can_execute,
        allowed_scope=_allowed_scope(category, can_execute, profile.id in SUBAGENT_WRITERS),
        start_commands=start,
        close_commands=close,
        forbidden=COMMON_FORBIDDEN,
        output_contract=_output_contract(category, can_execute),
        prompt=prompt,
    )


def _prompt(profile: ModelProfile, category: Category, role: str, can_execute: bool) -> str:
    suffix = profile.suffix
    writer = profile.id in SUBAGENT_WRITERS
    lines = [
        f"Cartographia model benchmark. Model: {profile.display_name}.",
        f"Category {category.id}: {category.name}. Role: {role}.",
        "Repo main is the single source of truth.",
    ]
    if can_execute and writer:
        lines.extend(
            [
                "You work in a task worktree cut from the coordinator's base commit: do not pull, push or open a PR.",
                "Run the local checks (compileall, unittest) and the declared judge, not just a description.",
                f"Use suffix _{suffix} for duel files when names can collide.",
                f"Judge: {category.judge}.",
                "Do not edit CHANGELOG/ROADMAP/TRASPASOS; commit on the task branch and report the SHA.",
            ]
        )
    elif can_execute:
        lines.extend(
            [
                "Start with: git pull --rebase origin main.",
                "Run the required judge, not just a description.",
                f"Use suffix _{suffix} for duel files when names can collide.",
                f"Judge: {category.judge}.",
                "Close with CHANGELOG/ROADMAP if relevant, handoff, commit and push.",
            ]
        )
    else:
        lines.extend(
            [
                "You do not have enough execution authority for this category.",
                "Return only analysis, review notes or a proposed patch.",
                "Do not mark the task as passed; local verification is required.",
                f"Expected judge after handoff: {category.judge}.",
            ]
        )
    lines.append("Do not inspect another model's answer during a duel.")
    return "\n".join(lines)


def _as_markdown(behavior: Behavior) -> str:
    data = asdict(behavior)
    lines = [
        f"# {behavior.id}",
        "",
        f"- Model: {behavior.model}",
        f"- Category: {behavior.category}",
        f"- Role: {behavior.role}",
        f"- Can execute: {str(behavior.can_execute).lower()}",
        f"- Needs verification: {str(behavior.verification_required).lower()}",
        "",
        "## Allowed scope",
        "",
    ]
    lines.extend(f"- `{item}`" for item in data["allowed_scope"])
    lines.extend(["", "## Start commands", ""])
    lines.extend(f"- `{item}`" for item in data["start_commands"] or ["none"])
    lines.extend(["", "## Close commands", ""])
    lines.extend(f"- `{item}`" for item in data["close_commands"] or ["none"])
    lines.extend(["", "## Forbidden", ""])
    lines.extend(f"- {item}" for item in data["forbidden"])
    lines.extend(["", "## Output contract", ""])
    lines.extend(f"- {item}" for item in data["output_contract"])
    lines.extend(["", "## Prompt", "", "```text", behavior.prompt, "```"])
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Model id, e.g. claude-coordinator, claude-core-implementer, claude-devsecops")
    parser.add_argument("--category", help="Benchmark category A-I")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--list-categories", action="store_true")
    return parser


def _print_rows(rows: Iterable[tuple[str, str]]) -> None:
    for key, value in rows:
        print(f"{key}\t{value}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.list_models:
        _print_rows((key, item.display_name) for key, item in sorted(MODEL_REGISTRY.items()))
        return 0
    if args.list_categories:
        _print_rows((key, item.name) for key, item in sorted(CATEGORIES.items()))
        return 0
    if not args.model or not args.category:
        parser.error("--model and --category are required unless listing")
    try:
        behavior = behavior_for(args.model, args.category)
    except ValueError as exc:  # error de uso: mensaje limpio, no traceback
        print(f"error: {exc}")
        return 2
    if args.format == "markdown":
        print(_as_markdown(behavior))
    else:
        print(json.dumps(asdict(behavior), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
