# Lote Unreal para TODAS las categorias. Se ejecuta DENTRO de UE:
#   UnrealEditor-Cmd.exe <proyecto>.uproject -run=pythonscript ^
#     -script=tools/dcc_unreal_batch.py -unattended -nop4 -nosplash
#
# Importa el GLB de cada categoria via unreal/import_generated.import_mesh y
# comprueba does_asset_exist. Escribe informe consolidado. No modifica el repo git.
import sys, os, json, glob, traceback

# Repo: derivado de la ubicacion de este script (tools/ -> raiz).
try:
    REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    REPO = r"C:\Users\jade_\Documents\Empresa\cartographia"

sys.path.insert(0, os.path.join(REPO, "unreal"))
SAMPLES = os.path.join(REPO, "build", "all_035")
OUT = os.path.join(REPO, "build", "unreal_all")
os.makedirs(OUT, exist_ok=True)

results = []
try:
    import unreal
    import import_generated as ig
    cats = sorted(d for d in os.listdir(SAMPLES) if os.path.isdir(os.path.join(SAMPLES, d)))
    for cat in cats:
        entry = {"category": cat}
        glbs = sorted(glob.glob(os.path.join(SAMPLES, cat, "*.glb")))
        if not glbs:
            entry.update({"ok": False, "error": "sin glb"}); results.append(entry); continue
        try:
            paths = [str(p) for p in ig.import_mesh(glbs[0], f"/Game/Cartographia/Generated/{cat}")]
            exists = all(unreal.EditorAssetLibrary.does_asset_exist(p.split('.')[0]) for p in paths) if paths else False
            entry.update({"ok": bool(paths) and exists, "source": os.path.basename(glbs[0]),
                          "imported": paths, "assets_exist": exists})
        except Exception as e:
            entry.update({"ok": False, "source": os.path.basename(glbs[0]), "error": str(e)})
        results.append(entry)
except Exception as e:
    results.append({"ok": False, "error": str(e), "trace": traceback.format_exc()})

ok = sum(1 for r in results if r.get("ok"))
with open(os.path.join(OUT, "unreal_batch.json"), "w", encoding="utf-8") as f:
    json.dump({"tool": "unreal", "total": len(results), "ok": ok, "results": results},
              f, indent=2, ensure_ascii=False)
print(f"CARTOGRAPHIA_UNREAL_BATCH ok={ok}/{len(results)}")
for r in results:
    print("  [%s] %-15s %s" % ("OK " if r.get("ok") else "FAIL", r.get("category", "?"),
                                r.get("error") or ("asset_exists=%s" % r.get("assets_exist"))))
