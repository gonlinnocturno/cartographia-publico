# Validación de adaptadores DCC — 2026-07-23

Primera ejecución **real** (no leída) de los adaptadores de Blender y Houdini
contra una máquina con las tres aplicaciones instaladas. Metodología del
proyecto: verificar ejecutando, no leer el código.

## Entorno verificado

| Aplicación | Versión instalada | Ruta |
|---|---|---|
| Blender | 5.2.0 LTS (hash fbe6228777e7) | `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` |
| Houdini | 22.0.368 (completa) | `C:\Program Files\Side Effects Software\Houdini 22.0.368` |
| Unreal Engine | 5.8 | `C:\Program Files\Epic Games\UE_5.8` |

Muestra de entrada usada en ambos: `samples/generated/rock_formation/CH_RockFormation_8471.stl` (298 KB).

## Blender — ✅ VERIFICADO

- Comando: `blender --background --python blender/import_generated.py -- --input <stl> --output build/blender/CH_RockFormation_8471.blend`
- Exit 0. Importó el STL (Timer 'STL Import' 8.06 ms) y guardó el `.blend` (213 KB).
- `blender_report.json` reportado por el propio adaptador:
  - dimensiones: **31.0 × 27.056 × 15.082 mm** (en milímetros, coherente con la muestra)
  - vértices: 2990, caras: 5976
- Modo headless (`--background`): totalmente automatizable, sin GUI.

## Houdini — ✅ VERIFICADO

- Ejecutado con `hython.exe` sobre un wrapper que llama a `export_now()`.
- Exit 0. Construyó la red completa: `01_IMPORT (file)` → `02_CLEAN` →
  `03_POLYDOCTOR` → `04_NORMALS` → `OUT_PRINT (null)` → `EXPORT_STL (rop_geometry)`.
- Guardó el `.hip` (51 KB) y **exportó STL** vía el ROP: 1.72 MB.
  - El STL de salida es mayor que el de entrada porque Houdini re-tesela y
    limpia la malla (Clean + PolyDoctor + Normals). Esperado, no es un error.
- La versión completa de Houdini (no Apprentice) exporta STL sin restricciones.

## Unreal — ✅ VERIFICADO

- Se creó un proyecto UE 5.8 mínimo (`build/unreal/Cartographia.uproject`) con
  solo `PythonScriptPlugin` habilitado. La importación glTF la resuelve el
  framework **Interchange**, integrado por defecto en 5.8.
- Comando: `UnrealEditor-Cmd.exe Cartographia.uproject -run=pythonscript
  -script=<wrapper> -unattended -nop4 -nosplash`. El wrapper llama a
  `import_generated.import_mesh()` sobre el GLB de `rock_formation`.
- Exit 0. Interchange importó el GLB y creó el StaticMesh:
  - ruta del asset: `/Game/Cartographia/Generated/CH_RockFormation_8471/StaticMeshes/CH_RockFormation_8471`
  - `EditorAssetLibrary.does_asset_exist` → **true** (verificado, no solo devuelto)
  - `.uasset` presente en disco en `build/unreal/Content/...`.
- Único aviso, esperado: *"glTF Mesh: elementos primarios sin materiales
  asignados"* — el generador produce solo geometría, sin materiales. No es error.

### Aprendizaje (para no repetir)
- El primer intento **abortó (exit 3)** porque el `.uproject` pedía plugins
  inexistentes en 5.8 (`GLTFImporter`, `InterchangeEditor`). En UE 5.8 la
  importación glTF va por Interchange y **no** hay que declarar esos plugins:
  basta `PythonScriptPlugin`. Declarar un plugin ausente es fatal en el arranque.

## Salidas

Se generan en `build/` (ignorado por git; son artefactos regenerables):
`build/blender/` y `build/houdini/` con `.blend` / `.hip`, sus reportes JSON y
el STL exportado por Houdini.
