from __future__ import annotations
import argparse
import json
import math
import sys
from pathlib import Path

from . import SUPPORTED_CATEGORIES, VERSION
from .geometry import build_mesh, export_mesh
from .plan import generate_plan
from .recipe import load_recipe, validate_recipe
from .selection import evaluate_candidate, select_candidates


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def command_validate(args: argparse.Namespace) -> int:
    recipe = load_recipe(args.recipe)
    validate_recipe(recipe)
    plan = generate_plan(recipe)
    print(json.dumps({
        "ok": True,
        "name": plan["name"],
        "category": plan["category"],
        "primitives": len(plan["primitives"]),
        "curves": len(plan["curves"]),
        "terrain": len(plan["terrain"]),
    }, indent=2, ensure_ascii=False))
    return 0


def command_plan(args: argparse.Namespace) -> int:
    recipe = load_recipe(args.recipe)
    plan = generate_plan(recipe)
    output = Path(args.output or (Path(recipe["output"]["directory"]) / f"{plan['name']}_plan.json"))
    _write_json(output, plan)
    print(output.resolve())
    return 0


def command_build(args: argparse.Namespace) -> int:
    recipe = load_recipe(args.recipe)
    plan = generate_plan(recipe)
    out = Path(args.output or recipe["output"]["directory"])
    out.mkdir(parents=True, exist_ok=True)
    plan_path = out / f"{plan['name']}_plan.json"
    _write_json(plan_path, plan)
    mesh, report = build_mesh(plan, voxel_override_mm=args.voxel)
    formats = [x.lower() for x in (args.formats.split(",") if args.formats else recipe["output"].get("formats", ["stl","obj","glb"]))]
    exports = export_mesh(mesh, out, plan["name"], formats)
    report["exports"] = exports
    report["plan_path"] = str(plan_path.resolve())
    report_path = out / f"{plan['name']}_report.json"
    _write_json(report_path, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["bounds_ok"] else 2


def command_batch(args: argparse.Namespace) -> int:
    source = Path(args.directory)
    recipes = sorted(source.glob("*.json"))
    if not recipes:
        raise FileNotFoundError(f"No hay recetas en {source}")
    summary=[]
    for recipe_path in recipes:
        try:
            recipe=load_recipe(recipe_path); plan=generate_plan(recipe)
            out=Path(args.output)/plan["category"]
            mesh, report=build_mesh(plan,voxel_override_mm=args.voxel)
            exports=export_mesh(mesh,out,plan["name"],["stl","obj","glb"])
            _write_json(out/f"{plan['name']}_plan.json",plan)
            report["exports"]=exports
            _write_json(out/f"{plan['name']}_report.json",report)
            summary.append({"recipe":str(recipe_path),"ok":True,"category":plan["category"],"triangles":report["triangles"]})
        except Exception as exc:
            summary.append({"recipe":str(recipe_path),"ok":False,"error":str(exc)})
            if args.stop_on_error: break
    summary_path=Path(args.output)/"batch_report.json"; _write_json(summary_path,{"version":VERSION,"items":summary})
    print(summary_path.resolve())
    return 0 if all(item["ok"] for item in summary) else 1


def command_select(args: argparse.Namespace) -> int:
    if args.candidates <= 0:
        raise ValueError("--candidates debe ser positivo")
    if args.keep <= 0 or args.keep > args.candidates:
        raise ValueError("--keep debe estar entre 1 y --candidates")
    recipe = load_recipe(args.recipe)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    final_voxel = float(args.voxel or recipe["finish"]["voxel_mm"])
    evaluation_voxel = float(args.evaluation_voxel or max(final_voxel, 0.8))
    formats = [
        item.lower()
        for item in (
            args.formats.split(",")
            if args.formats
            else recipe["output"].get("formats", ["stl", "obj", "glb"])
        )
    ]
    evaluations = []
    failures = []
    for index in range(args.candidates):
        try:
            evaluations.append(evaluate_candidate(recipe, index, evaluation_voxel))
        except Exception as exc:
            failures.append({"index": index, "ok": False, "error": str(exc)})
    if not evaluations:
        raise RuntimeError("Ningún candidato pudo construirse")
    selected = select_candidates(evaluations, args.keep)
    selected_indexes = {item.index for item, _, _ in selected}
    candidates_report = []
    for item in evaluations:
        candidates_report.append({
            "index": item.index,
            "seed": item.seed,
            "name": item.name,
            "ok": True,
            "eligible": item.eligible,
            "selected": item.index in selected_indexes,
            "quality_score": item.quality_score,
            "metrics": item.metrics,
            "triangles": item.report["triangles"],
            "dimensions_mm": item.report["dimensions_mm"],
        })
    finalists = []
    final_ok = True
    for rank, (item, selection_score, diversity_distance) in enumerate(selected, start=1):
        candidate_out = out / f"selected_{rank:02d}"
        candidate_out.mkdir(parents=True, exist_ok=True)
        try:
            if math.isclose(evaluation_voxel, final_voxel, rel_tol=0.0, abs_tol=1e-9):
                mesh, report = item.mesh, dict(item.report)
            else:
                mesh, report = build_mesh(item.plan, voxel_override_mm=final_voxel)
            plan_path = candidate_out / f"{item.name}_plan.json"
            _write_json(plan_path, item.plan)
            exports = export_mesh(mesh, candidate_out, item.name, formats)
            report["exports"] = exports
            report["plan_path"] = str(plan_path.resolve())
            report_path = candidate_out / f"{item.name}_report.json"
            _write_json(report_path, report)
            export_ok = all(export.get("ok", False) for export in exports)
            triangle_budget = int(item.plan.get("finish", {}).get("max_triangles", 600000))
            geometry_ok = bool(
                report["bounds_ok"]
                and report["watertight"]
                and int(report["components"]) == 1
                and int(report["triangles"]) <= triangle_budget
            )
            final_ok = final_ok and geometry_ok and export_ok
            finalists.append({
                "rank": rank,
                "candidate_index": item.index,
                "seed": item.seed,
                "name": item.name,
                "quality_score": item.quality_score,
                "selection_score": selection_score,
                "diversity_distance": diversity_distance,
                "report_path": str(report_path.resolve()),
                "ok": bool(geometry_ok and export_ok),
            })
        except Exception as exc:
            final_ok = False
            finalists.append({
                "rank": rank,
                "candidate_index": item.index,
                "seed": item.seed,
                "name": item.name,
                "ok": False,
                "error": str(exc),
            })
    selection_report = {
        "schema": "cartographia.selection-report/1",
        "version": VERSION,
        "recipe": str(Path(args.recipe).resolve()),
        "base_seed": int(recipe["seed"]),
        "candidate_count": args.candidates,
        "selected_count": args.keep,
        "evaluation_voxel_mm": evaluation_voxel,
        "final_voxel_mm": final_voxel,
        "candidates": candidates_report + failures,
        "selected": finalists,
    }
    report_path = out / "selection_report.json"
    _write_json(report_path, selection_report)
    print(report_path.resolve())
    return 0 if final_ok and len(finalists) == args.keep else 2


def parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(prog="cartographia",description="Generador procedural universal para impresión 3D")
    p.add_argument("--version",action="version",version=VERSION)
    sub=p.add_subparsers(dest="command",required=True)
    v=sub.add_parser("validate"); v.add_argument("recipe"); v.set_defaults(func=command_validate)
    pl=sub.add_parser("plan"); pl.add_argument("recipe"); pl.add_argument("-o","--output"); pl.set_defaults(func=command_plan)
    b=sub.add_parser("build"); b.add_argument("recipe"); b.add_argument("-o","--output"); b.add_argument("--voxel",type=float); b.add_argument("--formats",help="stl,obj,glb,ply"); b.set_defaults(func=command_build)
    ba=sub.add_parser("batch"); ba.add_argument("directory"); ba.add_argument("-o","--output",default="build/all_categories"); ba.add_argument("--voxel",type=float); ba.add_argument("--stop-on-error",action="store_true"); ba.set_defaults(func=command_batch)
    se=sub.add_parser("select",help="genera candidatos y conserva los más imprimibles y diversos")
    se.add_argument("recipe")
    se.add_argument("-o","--output",default="build/selection")
    se.add_argument("--candidates",type=int,default=20)
    se.add_argument("--keep",type=int,default=5)
    se.add_argument("--evaluation-voxel",type=float)
    se.add_argument("--voxel",type=float,help="voxel final de los candidatos elegidos")
    se.add_argument("--formats",help="stl,obj,glb,ply")
    se.set_defaults(func=command_select)
    ls=sub.add_parser("categories"); ls.set_defaults(func=lambda args: (print("\n".join(SUPPORTED_CATEGORIES)) or 0))
    return p


def main(argv: list[str] | None=None) -> int:
    try:
        args=parser().parse_args(argv)
        return int(args.func(args))
    except Exception as exc:
        print(f"ERROR: {exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
