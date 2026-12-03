# -*- coding: utf-8 -*-
"""Orquestador local de Cartographia — conecta núcleo + Blender + Unreal.

Arranque (desde la raíz del workspace):
    uvicorn orchestrator.app:app --port 8765
Luego abre http://127.0.0.1:8765 en el navegador.

Diseño:
  · Cola de trabajos en memoria con un worker en hilo de fondo.
  · Cada trabajo es una receta + destinos ["blender","unreal"].
  · Cadena: núcleo 5.0 (malla base) → Blender (malla definitiva) → Unreal (ver).
  · Cada herramienta corre EN TU PC; ninguna es obligatoria: si falta, ese
    paso queda "skipped" y la cadena continúa.
  · Progreso en vivo por Server-Sent Events (sin dependencias de WebSocket).
"""
from __future__ import annotations

import json
import hashlib
import os
import queue
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

WORKSPACE = Path(__file__).resolve().parents[1]
BUILD_DIR = WORKSPACE / "build" / "orchestrated"
STATIC_DIR = Path(__file__).resolve().parent / "static"
BUILD_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(WORKSPACE / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from workers import blender_worker            # noqa: E402
from workers.unreal_bridge import UnrealBridge  # noqa: E402
from orchestrator.store import InvalidTransition, JobNotFound, JobStore  # noqa: E402
from cartographia_generator import SUPPORTED_CATEGORIES, VERSION  # noqa: E402
from cartographia_generator.recipe import load_recipe  # noqa: E402

app = FastAPI(title="Cartographia Orchestrator", version="0.1")


# ----------------------------------------------------------------------------
# Modelo de trabajo y estado
# ----------------------------------------------------------------------------
class JobRequest(BaseModel):
    recipe: dict[str, Any]
    targets: list[str] = ["blender", "unreal"]


class CompareRequest(BaseModel):
    ids: list[str]


DB_PATH = Path(os.environ.get("CARTOGRAPHIA_DB", str(BUILD_DIR / "jobs.sqlite3")))
STORE = JobStore(DB_PATH)
STORE.recover_inflight()

JOBS: dict[str, dict[str, Any]] = {}
JOB_QUEUE: "queue.Queue[str]" = queue.Queue()
EVENT_BUS: dict[str, "queue.Queue[dict]"] = {}


def _hydrate(job_id: str) -> dict[str, Any]:
    record = STORE.get(job_id)
    JOBS[job_id] = {
        "id": record["id"], "recipe": record["recipe"], "targets": record["targets"],
        "status": record["state"], "stage": record["stage"], "events": record["events"],
        "result": record["result"], "preview_glb": record["preview_glb"],
    }
    EVENT_BUS.setdefault(job_id, queue.Queue())
    return JOBS[job_id]


def _recipe_digest(recipe: dict[str, Any]) -> str:
    payload = json.dumps(recipe, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _recipe_catalog() -> list[dict[str, Any]]:
    recipes_dir = WORKSPACE / "recipes"
    items: list[dict[str, Any]] = []
    for category in SUPPORTED_CATEGORIES:
        path = recipes_dir / f"{category}.json"
        if not path.is_file():
            continue
        recipe = load_recipe(path)
        recipe.pop("_source_path", None)
        items.append(
            {
                "category": category,
                "name": recipe.get("name"),
                "recipe": recipe,
                "source": str(path.relative_to(WORKSPACE)).replace("\\", "/"),
                "digest": _recipe_digest(recipe),
            }
        )
    return items


def _comparison_item(record: dict[str, Any]) -> dict[str, Any]:
    core = record.get("result", {}).get("core", {})
    report = core.get("report") or {}
    provenance = core.get("provenance") or {}
    return {
        "id": record["id"],
        "state": record["state"],
        "stage": record["stage"],
        "created_at": record["created_at"],
        "name": core.get("plan") or record.get("recipe", {}).get("name"),
        "recipe": record.get("recipe", {}),
        "provenance": provenance,
        "metrics": {
            key: report.get(key)
            for key in ("watertight", "components", "bounds_ok", "triangles", "volume_mm3", "dimensions_mm", "voxel_mm")
        },
        "preview_glb": record.get("preview_glb"),
        "result": record.get("result", {}),
    }


def _emit(job_id: str, stage: str, status: str, **extra: Any) -> None:
    evt = {"ts": time.time(), "stage": stage, "status": status, **extra}
    JOBS[job_id]["events"].append(evt)
    JOBS[job_id]["stage"] = stage
    JOBS[job_id]["status"] = status
    bus = EVENT_BUS.get(job_id)
    if bus:
        bus.put(evt)
    STORE.record_event(job_id, stage, status, **extra)
    if stage == "pipeline" and status in {"done", "error", "cancelled"}:
        final_state = {"done": "succeeded", "error": "failed", "cancelled": "cancelled"}[status]
        try:
            STORE.transition(job_id, final_state)
        except InvalidTransition:
            pass
    JOBS[job_id]["status"] = STORE.get(job_id)["state"]


# ----------------------------------------------------------------------------
# La cadena del pipeline
# ----------------------------------------------------------------------------
def run_pipeline(job_id: str) -> None:
    job = JOBS[job_id]
    recipe = job["recipe"]
    targets = job["targets"]
    out_dir = BUILD_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        if STORE.should_cancel(job_id):
            _emit(job_id, "pipeline", "cancelled", reason="requested_before_stage")
            return
        # --- Etapa 1: núcleo procedural 5.0 (Python puro) ---
        _emit(job_id, "core", "running")
        from cartographia_generator.recipe import normalize_recipe, validate_recipe
        from cartographia_generator.plan import generate_plan
        from cartographia_generator.geometry import build_mesh, export_mesh

        recipe = normalize_recipe(recipe)
        if not recipe.get("name"):
            cat = "".join(p.capitalize() for p in recipe["category"].split("_"))
            recipe["name"] = f"CH_{cat}_{recipe['seed']}"
        validate_recipe(recipe)
        plan = generate_plan(recipe)
        if not plan.get("name"):
            plan["name"] = recipe["name"]
        mesh, report = build_mesh(plan, voxel_override_mm=None)
        exports = export_mesh(mesh, out_dir, plan["name"], ["stl", "glb"])
        # export_mesh devuelve una lista de dicts [{format, ok, path, bytes}, ...]
        by_fmt = {e["format"]: e["path"] for e in exports if e.get("ok")}
        base_glb = by_fmt.get("glb")
        base_stl = by_fmt.get("stl")
        provenance = {
            "generator_version": VERSION,
            "recipe_digest": _recipe_digest(recipe),
            "category": plan["category"],
            "seed": plan["seed"],
            "targets": list(targets),
        }
        _emit(job_id, "core", "done", name=plan["name"],
              bounds_ok=report.get("bounds_ok"), glb=base_glb, stl=base_stl,
              metrics=report, provenance=provenance)
        job["result"]["core"] = {
            "plan": plan["name"], "glb": base_glb, "stl": base_stl,
            "report": report, "provenance": provenance,
        }
        STORE.set_result(job_id, job["result"], base_glb)
        job["preview_glb"] = base_glb

        # --- Etapa 2: Blender (malla definitiva) ---
        if "blender" in targets:
            if STORE.should_cancel(job_id):
                _emit(job_id, "pipeline", "cancelled", reason="requested_before_blender")
                return
            _emit(job_id, "blender", "running")
            out_blend = str(out_dir / f"{plan['name']}.blend")
            out_stl = str(out_dir / f"{plan['name']}_blender.stl")
            res = blender_worker.run(
                input_mesh=base_stl or base_glb, output_blend=out_blend,
                export_stl=out_stl, on_log=lambda line: _emit(job_id, "blender", "log", line=line),
            )
            _blender_status = "done" if res.get("status") == "ok" else "error"
            _emit(job_id, "blender", _blender_status,
                  **{k: v for k, v in res.items() if k != "status"})
            job["result"]["blender"] = res
            final_mesh = out_stl if res["status"] == "ok" else base_stl
        else:
            final_mesh = base_stl

        # --- Etapa 3: Unreal (visualización en tiempo real) ---
        if "unreal" in targets:
            if STORE.should_cancel(job_id):
                _emit(job_id, "pipeline", "cancelled", reason="requested_before_unreal")
                return
            _emit(job_id, "unreal", "running")
            bridge = UnrealBridge()
            res = bridge.import_asset(base_glb or final_mesh, spawn_in_level=True)
            _unreal_status = "done" if res.get("status") == "ok" else res.get("status", "error")
            _emit(job_id, "unreal", _unreal_status,
                  **{k: v for k, v in res.items() if k != "status"})
            job["result"]["unreal"] = res

        STORE.set_result(job_id, job["result"], job.get("preview_glb"))
        _emit(job_id, "pipeline", "done")
    except Exception as exc:  # noqa: BLE001
        _emit(job_id, "pipeline", "error", detail=str(exc),
              trace=traceback.format_exc().splitlines()[-4:])


def worker_loop() -> None:
    while True:
        job_id = JOB_QUEUE.get()
        try:
            if STORE.claim(job_id):
                _hydrate(job_id)
                run_pipeline(job_id)
        except BaseException:  # noqa: BLE001 — jamás dejar morir el hilo/servidor
            try:
                _emit(job_id, "pipeline", "error",
                      detail="fallo interno", trace=traceback.format_exc().splitlines()[-4:])
            except Exception:
                pass
        finally:
            JOB_QUEUE.task_done()


for _pending_id in STORE.pending_ids():
    _hydrate(_pending_id)
    JOB_QUEUE.put(_pending_id)
threading.Thread(target=worker_loop, daemon=True).start()


# ----------------------------------------------------------------------------
# API
# ----------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "blender": blender_worker.find_blender(),
        "unreal_alive": UnrealBridge().is_alive(),
        "workers": {
            "blender": blender_worker.capabilities(),
            "unreal": UnrealBridge().capabilities(probe=False),
        },
    }


@app.get("/api/recipes")
def recipe_catalog() -> dict[str, Any]:
    """Return the versioned recipe catalog used by the Studio editor."""
    items = _recipe_catalog()
    return {"version": VERSION, "items": items}


@app.get("/api/recipes/{category}")
def recipe_detail(category: str) -> dict[str, Any]:
    for item in _recipe_catalog():
        if item["category"] == category:
            return item
    raise HTTPException(404, "receta desconocida")


@app.post("/api/jobs")
def create_job(req: JobRequest) -> dict[str, Any]:
    job_id = uuid.uuid4().hex[:12]
    STORE.create(job_id, req.recipe, req.targets)
    _hydrate(job_id)
    JOB_QUEUE.put(job_id)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict[str, Any]:
    try:
        record = STORE.get(job_id)
    except JobNotFound:
        raise HTTPException(404, "job desconocido")
    return {
        "id": record["id"], "status": record["state"], "stage": record["stage"],
        "result": record["result"], "preview_glb": record["preview_glb"], "events": record["events"],
        "attempt": record["attempt"], "max_attempts": record["max_attempts"],
    }


@app.get("/api/jobs")
def job_history(limit: int = 50, state: str | None = None) -> dict[str, Any]:
    try:
        records = STORE.list_jobs(limit=limit, state=state)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"items": [_comparison_item(record) for record in records]}


def _compare_records(ids: list[str]) -> dict[str, Any]:
    unique_ids = list(dict.fromkeys(ids))
    if not 2 <= len(unique_ids) <= 5:
        raise HTTPException(400, "se requieren entre 2 y 5 trabajos distintos")
    try:
        records = [STORE.get(job_id) for job_id in unique_ids]
    except JobNotFound as exc:
        raise HTTPException(404, f"trabajo desconocido: {exc.args[0]}") from exc
    items = [_comparison_item(record) for record in records]
    base = items[0]["metrics"]
    deltas: list[dict[str, Any]] = []
    for item in items:
        metrics = item["metrics"]
        deltas.append(
            {
                "id": item["id"],
                "triangles_delta": _numeric_delta(metrics.get("triangles"), base.get("triangles")),
                "volume_mm3_delta": _numeric_delta(metrics.get("volume_mm3"), base.get("volume_mm3")),
                "dimensions_mm_delta": _dimensions_delta(metrics.get("dimensions_mm"), base.get("dimensions_mm")),
            }
        )
    return {"items": items, "baseline_id": items[0]["id"], "deltas_from_baseline": deltas}


def _numeric_delta(value: Any, baseline: Any) -> float | None:
    if value is None or baseline is None:
        return None
    return round(float(value) - float(baseline), 6)


def _dimensions_delta(value: Any, baseline: Any) -> dict[str, float] | None:
    if not isinstance(value, dict) or not isinstance(baseline, dict):
        return None
    return {
        key: round(float(value.get(key, 0.0)) - float(baseline.get(key, 0.0)), 6)
        for key in ("width", "depth", "height")
    }


@app.get("/api/compare")
def compare_jobs(ids: str) -> dict[str, Any]:
    return _compare_records([item.strip() for item in ids.split(",") if item.strip()])


@app.post("/api/compare")
def compare_jobs_post(req: CompareRequest) -> dict[str, Any]:
    return _compare_records(req.ids)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    try:
        record = STORE.request_cancel(job_id)
    except JobNotFound:
        raise HTTPException(404, "job desconocido")
    _hydrate(job_id)
    return {"job_id": job_id, "status": record["state"]}


@app.post("/api/jobs/{job_id}/retry")
def retry_job(job_id: str) -> dict[str, Any]:
    try:
        record = STORE.retry(job_id)
    except JobNotFound:
        raise HTTPException(404, "job desconocido")
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc))
    _hydrate(job_id)
    JOB_QUEUE.put(job_id)
    return {"job_id": job_id, "status": record["state"], "attempt": record["attempt"]}


@app.get("/api/jobs/{job_id}/stream")
def job_stream(job_id: str) -> StreamingResponse:
    if job_id not in JOBS:
        try:
            _hydrate(job_id)
        except JobNotFound:
            raise HTTPException(404, "job desconocido")

    def gen():
        bus = EVENT_BUS[job_id]
        # reenviar lo ya ocurrido
        for evt in list(STORE.get(job_id)["events"]):
            yield f"data: {json.dumps(evt)}\n\n"
        while True:
            try:
                evt = bus.get(timeout=30)
            except queue.Empty:
                yield ": keep-alive\n\n"
                continue
            yield f"data: {json.dumps(evt)}\n\n"
            if evt["stage"] == "pipeline" and evt["status"] in ("done", "error"):
                break

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/jobs/{job_id}/preview")
def job_preview(job_id: str):
    from fastapi.responses import FileResponse
    try:
        j = STORE.get(job_id)
    except JobNotFound:
        raise HTTPException(404, "job desconocido")
    if not j.get("preview_glb"):
        raise HTTPException(404, "sin preview todavía")
    return FileResponse(j["preview_glb"], media_type="model/gltf-binary")


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    idx = STATIC_DIR / "index.html"
    return idx.read_text(encoding="utf-8") if idx.exists() else "<h1>Cartographia Orchestrator</h1>"
