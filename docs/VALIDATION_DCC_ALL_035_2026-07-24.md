# Validación DCC completa — 12 categorías a 0.35 mm (2026-07-24)

Cierre de la Fase 1: los **tres** adaptadores DCC ejecutados **por lote** sobre
las 12 categorías a resolución final 0.35 mm. Verificar ejecutando, no describir.

Entrada: STL/GLB a 0.35 generados por Sol (`build/all_035/` + rock_formation).

## Resultado global

| Herramienta | Arnés | Resultado |
|---|---|---|
| **Blender 5.2** | `tools/dcc_blender_smoketest.py` | **12/12** cargan, **12/12 cerradas** (0 no-manifold) |
| **Houdini 22.0.368** | `tools/dcc_houdini_batch.py` (hython) | **12/12** red completa + STL exportado (9–17 MB) |
| **Unreal 5.8** | `tools/dcc_unreal_batch.py` (UnrealEditor-Cmd) | **12/12** importados, `does_asset_exist=True` |

Categorías: alien_organic, bones, cactus, coral, crystals, fungi, industrial,
plants, rock_formation, roots, temple_ruins, terrain.

## Detalle

- **Blender:** import headless de cada STL, comprobación de manifold con `bmesh`.
  Dimensiones coherentes (31–39 mm). rock_formation: 31.507×27.67×14.854 mm,
  que **coincide** con la medida trimesh de Sol (31.5068×27.6697×14.8538) —
  dos herramientas independientes de acuerdo.
- **Houdini:** por cada categoría, red `File→Clean→PolyDoctor→Normals→ROP` y
  export STL vía ROP. Los 12 STL de salida son no triviales (9.878.806 a
  16.910.667 bytes); Houdini re-tesela y limpia, de ahí el mayor tamaño.
- **Unreal:** un solo arranque de UE 5.8, importa los 12 GLB por Interchange a
  `/Game/Cartographia/Generated/<categoria>/...`. Los 12 `StaticMesh` existen en
  el registro de assets. Aviso esperado por categoría: glTF sin materiales (el
  generador solo produce geometría).

## Reproducir

```bash
# Blender
blender --background --python tools/dcc_blender_smoketest.py -- --samples build/all_035 --out build/dcc_smoketest_035
# Houdini
"<Houdini>/bin/hython.exe" tools/dcc_houdini_batch.py -- --samples build/all_035 --out build/houdini_all
# Unreal
UnrealEditor-Cmd.exe build/unreal/Cartographia.uproject -run=pythonscript -script=tools/dcc_unreal_batch.py -unattended -nop4 -nosplash
```

Salidas en `build/` (ignorado por git; regenerable). Informes JSON:
`build/dcc_smoketest_035/blender_smoketest.json`, `build/houdini_all/houdini_batch.json`,
`build/unreal_all/unreal_batch.json`.

## Estado

**Fase 1 cerrada por completo.** Núcleo a 0.35 validado (Sol) + los tres DCC en
lote (Opus). Siguiente: Fase 2 — calidad artística.
