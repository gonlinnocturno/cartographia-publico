# Ejecutar dentro del Unreal Editor con Python Editor Script Plugin activo.
from __future__ import annotations
from pathlib import Path
import unreal


def import_mesh(source_file: str, destination_path: str="/Game/Cartographia/Generated"):
    source=Path(source_file).resolve()
    if not source.exists(): raise FileNotFoundError(source)
    task=unreal.AssetImportTask()
    task.set_editor_property("filename",str(source))
    task.set_editor_property("destination_path",destination_path)
    task.set_editor_property("automated",True)
    task.set_editor_property("save",True)
    task.set_editor_property("replace_existing",True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths=list(task.get_editor_property("imported_object_paths"))
    unreal.log(f"[Cartographia] Importados: {paths}")
    return paths
