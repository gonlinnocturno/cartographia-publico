# Lote Houdini (hython) para TODAS las categorias.
# Ejecutar:
#   "<Houdini>/bin/hython.exe" tools/dcc_houdini_batch.py -- --samples build/all_035 --out build/houdini_all
#
# Para cada categoria toma el STL, ejecuta el adaptador houdini/import_generated
# (red File->Clean->PolyDoctor->Normals->ROP) y exporta un STL. Valida que el ROP
# produjo salida no trivial. Escribe informe consolidado JSON. No modifica el repo.
from __future__ import annotations
import sys, os, json, argparse
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "houdini"))
import import_generated as ig  # noqa: E402


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--samples", default="build/all_035")
    p.add_argument("--out", default="build/houdini_all")
    return p.parse_args(argv)


def main():
    a = parse()
    samples = (REPO / a.samples).resolve()
    out = (REPO / a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for cat in sorted(d for d in samples.iterdir() if d.is_dir()):
        stls = sorted(cat.glob("*.stl"))
        entry = {"category": cat.name}
        if not stls:
            entry.update({"ok": False, "error": "sin STL"})
            results.append(entry); continue
        target = out / cat.name / (stls[0].stem + ".stl")
        try:
            ig.export_now(str(stls[0]), str(target))
            size = target.stat().st_size if target.exists() else 0
            entry.update({"ok": size > 1000, "source": stls[0].name,
                          "output_bytes": size})
        except Exception as e:
            entry.update({"ok": False, "source": stls[0].name, "error": str(e)})
        results.append(entry)

    ok = sum(1 for r in results if r.get("ok"))
    (out / "houdini_batch.json").write_text(
        json.dumps({"tool": "houdini", "total": len(results), "ok": ok,
                    "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CARTOGRAPHIA_HOUDINI_BATCH ok={ok}/{len(results)}")
    for r in results:
        flag = "OK " if r.get("ok") else "FAIL"
        print(f"  [{flag}] {r['category']:<15} {r.get('output_bytes', r.get('error'))}")


if __name__ == "__main__":
    main()
