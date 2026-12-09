"""SpatialForge GPU Worker & Full-Stack API Server (FastAPI + SSE).

Exposes:
- GET  /health                   Hardware / VRAM / worker readiness probe
- GET  /api/v1/scenes            List pre-baked & dynamically generated scenes
- GET  /api/v1/scenes/{scene_id} Fetch full SceneManifest JSON
- POST /api/v1/generate          Real-time SSE progress stream -> SceneManifest
- POST /api/v1/focus             Natural-language 3D camera focus resolver
- GET  /assets/...               Static .glb LOD files with ETag + Cache-Control
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from .asset_generator import Neural3DGenerator
from .job_queue import GenerationJobStore
from .mesh_optimizer import generate_lod_pyramid
from .planner_agent import SpatialPlannerAgent
from .schemas import (
    CameraFocusResult,
    FocusQueryRequest,
    GenerateSceneRequest,
    GenerationPhase,
    GenerationProgressEvent,
    LodBenchmarkSummary,
    LodTier,
    SceneManifest,
    SceneObject,
    Vec3,
)
from .vram_manager import VramBudgetManager


def _default_assets_dir() -> Path:
    env_dir = os.environ.get("SPATIALFORGE_ASSETS_DIR")
    if env_dir:
        return Path(env_dir)
    repo_docs_scenes = Path(__file__).resolve().parents[2] / "docs" / "scenes"
    repo_docs_scenes.mkdir(parents=True, exist_ok=True)
    return repo_docs_scenes


def create_app(assets_dir: Path | None = None) -> FastAPI:
    root_dir = (assets_dir or _default_assets_dir()).resolve()
    root_dir.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="SpatialForge GPU Worker API",
        version="0.1.0",
        description="Walkthrough video to offline 3D store maps — rider last-100m navigation & open-kitchen inspection",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    vram_manager = VramBudgetManager()
    job_store = GenerationJobStore(root_dir / "_jobs.sqlite3")
    planner = SpatialPlannerAgent(
        model_id=os.environ.get("SPATIALFORGE_LLM_MODEL"),
        lora_adapter_path=os.environ.get("SPATIALFORGE_LORA_PATH"),
    )
    generator = Neural3DGenerator(
        backend=os.environ.get("SPATIALFORGE_3D_BACKEND", "auto"),
        vram_manager=vram_manager,
        work_dir=root_dir / "_cache",
    )

    scene_index: dict[str, SceneManifest] = {}

    def _reload_existing_scenes() -> None:
        for manifest_file in root_dir.glob("*/scene.json"):
            try:
                manifest = SceneManifest.model_validate_json(
                    manifest_file.read_text(encoding="utf-8")
                )
                scene_index[manifest.scene_id] = manifest
            except Exception:
                continue

    _reload_existing_scenes()
    app.mount("/assets", StaticFiles(directory=str(root_dir)), name="assets")

    @app.get("/health")
    async def health() -> dict:
        hw = vram_manager.detect_hardware()
        return {
            "status": "ok",
            "service": "spatialforge-worker",
            "version": "0.1.0",
            "hardware": hw,
            "loaded_scenes": len(scene_index),
            "vram_history_count": len(vram_manager.history),
        }

    @app.get("/api/v1/scenes")
    async def list_scenes() -> dict:
        _reload_existing_scenes()
        items = [
            {
                "scene_id": s.scene_id,
                "title": s.title,
                "prompt": s.prompt,
                "lighting": s.lighting.value,
                "object_count": len(s.objects),
                "benchmark": s.benchmark.model_dump(),
            }
            for s in scene_index.values()
        ]
        return {"scenes": items}

    @app.get("/api/v1/jobs")
    async def list_jobs() -> dict:
        return {
            "stats": job_store.summary_stats(),
            "jobs": [j.to_dict() for j in job_store.list_recent(25)],
        }

    @app.get("/api/v1/scenes/{scene_id}", response_model=SceneManifest)
    async def get_scene(scene_id: str) -> SceneManifest:
        _reload_existing_scenes()
        if scene_id not in scene_index:
            raise HTTPException(status_code=404, detail=f"Scene '{scene_id}' not found")
        return scene_index[scene_id]

    @app.get("/api/v1/stores/{scene_id}/navigation")
    async def get_store_navigation(scene_id: str) -> dict:
        _reload_existing_scenes()
        manifest = scene_index.get(scene_id)
        if manifest is None:
            raise HTTPException(status_code=404, detail=f"Store '{scene_id}' not found")
        return {
            "scene_id": manifest.scene_id,
            "store_meta": manifest.store_meta.model_dump() if manifest.store_meta else None,
            "navigation_route": (
                manifest.navigation_route.model_dump() if manifest.navigation_route else None
            ),
        }

    @app.get("/api/v1/stores/{scene_id}/audit")
    async def get_store_kitchen_audit(scene_id: str) -> dict:
        _reload_existing_scenes()
        manifest = scene_index.get(scene_id)
        if manifest is None:
            raise HTTPException(status_code=404, detail=f"Store '{scene_id}' not found")
        return {
            "scene_id": manifest.scene_id,
            "store_meta": manifest.store_meta.model_dump() if manifest.store_meta else None,
            "kitchen_audit": [item.model_dump() for item in manifest.kitchen_audit],
        }

    @app.post("/api/v1/focus", response_model=CameraFocusResult)
    async def focus_object(req: FocusQueryRequest) -> CameraFocusResult:
        _reload_existing_scenes()
        manifest = scene_index.get(req.scene_id)
        if manifest is None:
            raise HTTPException(status_code=404, detail=f"Scene '{req.scene_id}' not found")
        return resolve_spatial_focus(manifest, req.query)

    @app.post("/api/v1/generate")
    async def generate_scene_sse(req: GenerateSceneRequest) -> StreamingResponse:
        async def event_stream() -> AsyncGenerator[str, None]:
            def sse(ev: GenerationProgressEvent) -> str:
                return f"event: {ev.phase.value}\ndata: {ev.model_dump_json()}\n\n"

            try:
                yield sse(
                    GenerationProgressEvent(
                        phase=GenerationPhase.PLANNING,
                        progress=0.08,
                        message="Spatial-LLM is decomposing prompt into 3D layout JSON...",
                    )
                )
                await asyncio.sleep(0.05)

                planned, diag_before, diag_after = planner.plan_scene(
                    prompt=req.prompt,
                    scene_id=req.scene_id,
                    lighting=req.lighting,
                )

                yield sse(
                    GenerationProgressEvent(
                        phase=GenerationPhase.RESOLVING_LAYOUT,
                        progress=0.18,
                        message=(
                            f"AABB Collision Solver verified {len(planned.objects)} objects "
                            f"(collisions: {diag_before.collision_count} -> {diag_after.collision_count})."
                        ),
                        total_objects=len(planned.objects),
                    )
                )
                await asyncio.sleep(0.05)

                scene_dir = root_dir / planned.scene_id
                scene_dir.mkdir(parents=True, exist_ok=True)
                scene_objects: list[SceneObject] = []
                used_backends = set()

                total = max(1, len(planned.objects))
                for idx, planned_obj in enumerate(planned.objects):
                    yield sse(
                        GenerationProgressEvent(
                            phase=GenerationPhase.GENERATING_ASSETS,
                            progress=round(0.20 + 0.55 * (idx / total), 3),
                            message=f"Synthesizing 3D mesh for '{planned_obj.name}' ({idx + 1}/{total})...",
                            current_object=planned_obj.id,
                            completed_objects=idx,
                            total_objects=total,
                        )
                    )
                    mesh_scene, backend_name = await asyncio.to_thread(
                        generator.generate, planned_obj
                    )
                    used_backends.add(backend_name)

                    yield sse(
                        GenerationProgressEvent(
                            phase=GenerationPhase.OPTIMIZING_LOD,
                            progress=round(0.20 + 0.55 * ((idx + 0.6) / total), 3),
                            message=f"Baking High/Mid/Low LOD pyramid for '{planned_obj.name}'...",
                            current_object=planned_obj.id,
                            completed_objects=idx,
                            total_objects=total,
                        )
                    )
                    lods, _ = await asyncio.to_thread(
                        generate_lod_pyramid,
                        mesh_scene,
                        scene_dir,
                        planned_obj.id,
                        f"/assets/{planned.scene_id}",
                        True,
                    )

                    scene_objects.append(
                        SceneObject(
                            id=planned_obj.id,
                            name=planned_obj.name,
                            category=planned_obj.category,
                            prompt=planned_obj.prompt,
                            description=planned_obj.description,
                            support_surface=planned_obj.support_surface,
                            transform=planned_obj.transform,
                            bbox=planned_obj.bbox,
                            tags=planned_obj.tags,
                            lods=lods,
                        )
                    )

                benchmark = summarize_scene_benchmark(
                    scene_objects,
                    collisions_before=diag_before.collision_count,
                    collisions_after=diag_after.collision_count,
                )

                manifest = SceneManifest(
                    scene_id=planned.scene_id,
                    title=planned.title,
                    prompt=planned.prompt,
                    lighting=planned.lighting,
                    generator=",".join(sorted(used_backends)),
                    room_bounds=planned.room_bounds,
                    objects=scene_objects,
                    benchmark=benchmark,
                )
                (scene_dir / "scene.json").write_text(
                    manifest.model_dump_json(indent=2), encoding="utf-8"
                )
                scene_index[manifest.scene_id] = manifest

                yield sse(
                    GenerationProgressEvent(
                        phase=GenerationPhase.READY,
                        progress=1.0,
                        message=f"Scene '{manifest.title}' ready with 3-tier adaptive LODs!",
                        completed_objects=total,
                        total_objects=total,
                        scene=manifest,
                    )
                )
            except Exception as exc:
                yield sse(
                    GenerationProgressEvent(
                        phase=GenerationPhase.ERROR,
                        progress=1.0,
                        message=f"Generation failed: {exc}",
                    )
                )

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    return app


def summarize_scene_benchmark(
    objects: list[SceneObject],
    collisions_before: int = 0,
    collisions_after: int = 0,
) -> LodBenchmarkSummary:
    hi_t = sum(o.lods[LodTier.HIGH].triangles for o in objects if LodTier.HIGH in o.lods)
    mi_t = sum(o.lods[LodTier.MID].triangles for o in objects if LodTier.MID in o.lods)
    lo_t = sum(o.lods[LodTier.LOW].triangles for o in objects if LodTier.LOW in o.lods)
    hi_b = sum(o.lods[LodTier.HIGH].size_bytes for o in objects if LodTier.HIGH in o.lods)
    mi_b = sum(o.lods[LodTier.MID].size_bytes for o in objects if LodTier.MID in o.lods)
    lo_b = sum(o.lods[LodTier.LOW].size_bytes for o in objects if LodTier.LOW in o.lods)

    mid_red = round(100.0 * (1.0 - mi_b / max(1, hi_b)), 1)
    low_red = round(100.0 * (1.0 - lo_b / max(1, hi_b)), 1)
    return LodBenchmarkSummary(
        high_total_triangles=hi_t,
        mid_total_triangles=mi_t,
        low_total_triangles=lo_t,
        high_total_bytes=hi_b,
        mid_total_bytes=mi_b,
        low_total_bytes=lo_b,
        mid_size_reduction_pct=mid_red,
        low_size_reduction_pct=low_red,
        collisions_before_solver=collisions_before,
        collisions_after_solver=collisions_after,
    )


def resolve_spatial_focus(manifest: SceneManifest, query: str) -> CameraFocusResult:
    """Match a natural-language query to the best 3D object and compute camera orbit pose."""
    q = query.strip().lower()
    best_obj = manifest.objects[0]
    best_score = -1.0

    for obj in manifest.objects:
        score = 0.0
        haystack = " ".join(
            [obj.id, obj.name, obj.category, obj.description, " ".join(obj.tags)]
        ).lower()
        if q in haystack:
            score += 4.0
        for tag in obj.tags:
            if tag.lower() in q or q in tag.lower():
                score += 3.0
        for token in q.split():
            if len(token) >= 2 and token in haystack:
                score += 1.5
        if score > best_score:
            best_score = score
            best_obj = obj

    pos = best_obj.transform.position
    center_y = pos.y + best_obj.bbox.height * 0.52
    radius = max(best_obj.bbox.width, best_obj.bbox.height, best_obj.bbox.depth)
    dist = max(0.85, radius * 2.2)

    return CameraFocusResult(
        object_id=best_obj.id,
        object_name=best_obj.name,
        score=round(max(0.0, best_score), 2),
        target=Vec3(x=round(pos.x, 3), y=round(center_y, 3), z=round(pos.z, 3)),
        camera_position=Vec3(
            x=round(pos.x + dist * 0.55, 3),
            y=round(center_y + dist * 0.42, 3),
            z=round(pos.z + dist * 0.85, 3),
        ),
        explanation=f"Focused camera onto '{best_obj.name}' ({best_obj.category}) at ({pos.x:.2f}, {center_y:.2f}, {pos.z:.2f}).",
    )


app = create_app()
