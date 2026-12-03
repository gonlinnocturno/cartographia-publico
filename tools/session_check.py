#!/usr/bin/env python
"""Gate de sesión de Cartographia — la MISMA comprobación para toda sesión Claude.

Uso:
    python tools/session_check.py            # gate estándar (rápido)
    python tools/session_check.py --geometry # + valida STL de muestra con trimesh
    python tools/session_check.py --dcc      # + smoke test en Blender (lento)

Qué comprueba (gate estándar):
  1. Git: ¿el repo local está sincronizado con origin/main? (avisa si diverge)
  2. compileall de todo el código Python del repo.
  3. Los tests (`unittest discover -s tests`).

Sale con código != 0 si algo falla. Pensado para correr:
  - AL INICIAR sesión (cualquiera de las dos IA): confirma base verde antes de tocar.
  - AL CERRAR sesión: confirma que lo hecho sigue verde antes de commit+push.

No modifica el repo. Los pasos --geometry/--dcc requieren deps del proyecto
instaladas (trimesh) y Blender respectivamente.
"""
from __future__ import annotations
import argparse
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
PY_DIRS = ["src", "tests", "blender", "houdini", "unreal", "tools", "orchestrator"]
# Tests de invariantes de seguridad. `unittest discover` no echa en falta un
# modulo borrado, asi que el gate exige su presencia por nombre (ADR-0014).
REQUIRED_INVARIANT_TESTS = (
    "tests/test_devsecops_assignment.py",
    "tests/test_ci_workflow_integrity.py",
    "tests/test_claude_only_flow.py",
    "tests/test_guard_writer.py",
)


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError as e:
        return 127, str(e)


def check_git() -> bool:
    print("· git: comprobando sincronía con origin/main …")
    _run(["git", "fetch", "origin", "--quiet"])
    rc, local = _run(["git", "rev-parse", "HEAD"])
    _, origin = _run(["git", "rev-parse", "origin/main"])
    _, dirty = _run(["git", "status", "--porcelain"])
    if rc != 0:
        print("  ! no es un repo git o git no disponible")
        return True  # no bloquea el gate por esto
    if local != origin:
        _, behind = _run(["git", "rev-list", "--count", "HEAD..origin/main"])
        _, ahead = _run(["git", "rev-list", "--count", "origin/main..HEAD"])
        print(f"  ! DIVERGE de origin/main (detrás {behind}, delante {ahead}).")
        print("    Haz 'git pull --rebase origin main' antes de trabajar.")
    else:
        print("  ok sincronizado con origin/main")
    if dirty:
        print(f"  · working tree con cambios sin commitear ({len(dirty.splitlines())} archivos)")
    return True


def check_compile() -> bool:
    print("· compileall del código Python …")
    import compileall
    ok = True
    for d in PY_DIRS:
        path = REPO / d
        if path.exists():
            if not compileall.compile_dir(str(path), quiet=1, force=False):
                ok = False
    print("  ok compila" if ok else "  ! FALLO de compilación")
    return ok


def check_invariants() -> bool:
    print("· tests de invariantes de seguridad presentes …")
    ok = True
    for rel in REQUIRED_INVARIANT_TESTS:
        path = REPO / rel
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        # Un fichero vaciado a una clase con un test trivial no cuenta como invariante.
        present = "unittest.TestCase" in text and text.count("    def test_") >= 3
        ok = ok and present
        print(f"  {'ok ' if present else '!  FALTA o vacio: '}{rel}")
    return ok


def check_tests() -> bool:
    print("· tests (unittest discover -s tests) …")
    import os
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                       cwd=REPO, capture_output=True, text=True, env=env)
    out = (p.stdout + p.stderr).strip()
    last = out.splitlines()[-3:] if out else []
    if p.returncode != 0:
        print("  detalle completo del fallo de tests:")
        print(out)
    for l in last:
        print("  " + l)
    ok = p.returncode == 0
    print("  ok tests en verde" if ok else "  ! FALLO en tests")
    return ok


def check_geometry() -> bool:
    print("· geometría: validando STL de muestra con trimesh …")
    try:
        import trimesh
    except ImportError:
        print("  ! trimesh no instalado — instala requirements en el .venv")
        return False
    samples = REPO / "samples" / "generated"
    ok = True
    for cat_dir in sorted(p for p in samples.iterdir() if p.is_dir()):
        stls = sorted(cat_dir.glob("*.stl"))
        if not stls:
            continue
        m = trimesh.load(stls[0], process=True)
        comps = len(m.split(only_watertight=False))
        good = bool(m.is_watertight) and comps == 1
        ok = ok and good
        print(f"  {'ok ' if good else '!  '}{cat_dir.name:<15} "
              f"watertight={m.is_watertight} comps={comps}")
    print("  ok geometría de muestra" if ok else "  ! alguna muestra no es válida")
    return ok


def check_dcc() -> bool:
    print("· DCC: smoke test en Blender (12 categorías) …")
    blender = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
    if not blender.exists():
        print("  ! Blender 5.2 no encontrado en la ruta esperada")
        return False
    rc, out = _run([str(blender), "--background", "--python",
                    str(REPO / "tools" / "dcc_blender_smoketest.py"), "--",
                    "--samples", "samples/generated", "--out", "build/dcc_smoketest"])
    line = next((l for l in out.splitlines() if "CARTOGRAPHIA_SMOKETEST" in l), "")
    print(f"  {line or '(sin resumen)'}")
    return "ok=12/12" in line


def main() -> int:
    ap = argparse.ArgumentParser(description="Gate de sesión de Cartographia")
    ap.add_argument("--geometry", action="store_true", help="valida STL de muestra con trimesh")
    ap.add_argument("--dcc", action="store_true", help="smoke test en Blender (lento)")
    args = ap.parse_args()

    print("=" * 60)
    print("  GATE DE SESIÓN — Cartographia")
    print("=" * 60)
    checks = [
        ("git", check_git),
        ("compile", check_compile),
        ("invariants", check_invariants),
        ("tests", check_tests),
    ]
    if args.geometry:
        checks.append(("geometry", check_geometry))
    if args.dcc:
        checks.append(("dcc", check_dcc))

    results = {name: fn() for name, fn in checks}
    print("-" * 60)
    gate_ok = all(results[k] for k in results if k != "git")
    for name, ok in results.items():
        print(f"  {name:<10} {'OK' if ok else 'FALLO'}")
    print("-" * 60)
    print("  RESULTADO:", "VERDE - puedes trabajar/cerrar" if gate_ok
          else "ROJO - arreglalo antes de trabajar/cerrar")
    print("=" * 60)
    return 0 if gate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
