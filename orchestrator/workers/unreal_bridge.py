# -*- coding: utf-8 -*-
"""Puente a Unreal Engine mediante su Remote Control API (HTTP).

A diferencia de Blender/Houdini, Unreal NO se lanza como proceso headless para
importar assets: se le habla por HTTP a un editor ya abierto que tenga activados
los plugins *Remote Control API* y *Python Editor Script Plugin*.

Este cliente:
  1. Comprueba si el servidor Remote Control responde (http://127.0.0.1:30010).
  2. Si responde, ejecuta una función Python en el editor que importa el GLB/FBX
     a /Game/Cartographia/Generated y lo coloca en el nivel.
  3. Si no responde, degrada con elegancia: devuelve estado "skipped" con
     instrucciones, en vez de romper toda la cadena.

Por diseño no requiere el paquete `unreal`: aquí solo hacemos HTTP.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .contracts import WorkerCapability

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 30010  # puerto por defecto del Remote Control HTTP de Unreal


class UnrealBridge:
    def __init__(self, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, timeout: float = 4.0):
        self.base = f"http://{host}:{port}"
        self.timeout = timeout

    # ---- transporte HTTP mínimo ----
    def _put(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method="PUT",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}

    def is_alive(self) -> bool:
        """True si hay un editor Unreal con Remote Control escuchando."""
        try:
            req = urllib.request.Request(self.base + "/remote/info", method="GET")
            with urllib.request.urlopen(req, timeout=self.timeout):
                return True
        except Exception:
            return False

    def capabilities(self, probe: bool = False, timeout_s: float | None = None) -> dict[str, object]:
        return WorkerCapability(
            "unreal", "remote_control_http", self.is_alive() if probe else False,
            "editor_boundary", timeout_s if timeout_s is not None else self.timeout,
        ).as_dict() | {"endpoint": self.base, "probed": probe}

    # ---- acción: ejecutar Python dentro del editor ----
    def run_python(self, script: str) -> dict[str, Any]:
        """Ejecuta código Python en el editor vía el endpoint de Remote Control."""
        return self._put("/remote/object/call", {
            "objectPath": "/Script/PythonScriptPlugin.Default__PythonScriptLibrary",
            "functionName": "ExecutePythonCommand",
            "parameters": {"PythonCommand": script},
            "generateTransaction": True,
        })

    def import_asset(self, mesh_path: str,
                     dest: str = "/Game/Cartographia/Generated",
                     spawn_in_level: bool = True) -> dict[str, Any]:
        """Importa una malla al proyecto y, opcionalmente, la coloca en el nivel.
        Devuelve un dict con estado; nunca lanza si Unreal no está disponible."""
        mesh = Path(mesh_path).resolve()
        if not mesh.exists():
            return {"status": "error", "detail": f"no existe la malla: {mesh}"}
        if not self.is_alive():
            return {
                "status": "skipped",
                "reason": "unreal_remote_control_no_disponible",
                "hint": ("Abre tu proyecto en Unreal, activa los plugins "
                         "'Remote Control API' y 'Python Editor Script Plugin', "
                         "reinicia el editor y vuelve a lanzar el paso."),
            }
        # el script corre DENTRO del editor: usa el módulo unreal nativo de allí
        p = str(mesh).replace("\\", "/")
        script = (
            "import unreal\n"
            f"task = unreal.AssetImportTask()\n"
            f"task.set_editor_property('filename', r'{p}')\n"
            f"task.set_editor_property('destination_path', '{dest}')\n"
            "task.set_editor_property('automated', True)\n"
            "task.set_editor_property('save', True)\n"
            "task.set_editor_property('replace_existing', True)\n"
            "unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])\n"
            "paths = list(task.get_editor_property('imported_object_paths'))\n"
        )
        if spawn_in_level:
            script += (
                "if paths:\n"
                "    a = unreal.EditorAssetLibrary.load_asset(paths[0])\n"
                "    if isinstance(a, unreal.StaticMesh):\n"
                "        loc = unreal.Vector(0,0,0)\n"
                "        unreal.EditorLevelLibrary.spawn_actor_from_object(a, loc)\n"
            )
        script += "unreal.log('[Cartographia] ' + str(paths))\n"
        try:
            self.run_python(script)
            return {"status": "ok", "destination": dest, "spawned": spawn_in_level}
        except urllib.error.URLError as exc:
            return {"status": "error", "detail": str(exc)}


if __name__ == "__main__":
    import sys
    b = UnrealBridge()
    print("Unreal vivo:", b.is_alive())
    if len(sys.argv) > 1:
        print(json.dumps(b.import_asset(sys.argv[1]), indent=2, ensure_ascii=False))
