"""3D Asset Synthesis Backends (Hunyuan3D-2 / TRELLIS on Colab A100 + High-Poly PBR Procedural).

All neural backends use 100% open-source HuggingFace weights ($0 extra API cost).
The ProceduralPBRBackend builds high-resolution subdivided PBR glTF 2.0 scenes so
offline CI, local Mac dev, and pre-baked GitHub Pages demos render real multi-part
3D objects with metallic/roughness/emissive materials and genuine LOD pyramids.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import trimesh

from .schemas import BoundingBox3D, PlannedObject
from .vram_manager import VramBudgetManager


def _pbr_material(
    name: str,
    rgba: Tuple[int, int, int, int],
    metallic: float = 0.2,
    roughness: float = 0.55,
    emissive: Optional[Tuple[int, int, int]] = None,
) -> trimesh.visual.material.PBRMaterial:
    base = [c / 255.0 for c in rgba]
    kwargs = {
        "name": name,
        "baseColorFactor": base,
        "metallicFactor": float(metallic),
        "roughnessFactor": float(roughness),
    }
    if emissive is not None:
        kwargs["emissiveFactor"] = [c / 255.0 for c in emissive]
    return trimesh.visual.material.PBRMaterial(**kwargs)


def _subdivide_for_lod(mesh: trimesh.Trimesh, iterations: int = 2) -> trimesh.Trimesh:
    """Subdivide mesh to realistic high-poly density for authentic LOD decimation tests."""
    m = mesh
    for _ in range(iterations):
        if len(m.faces) > 12000:
            break
        m = m.subdivide()
    return m


def _paint(
    mesh: trimesh.Trimesh,
    mat: trimesh.visual.material.PBRMaterial,
    subdiv: int = 1,
) -> trimesh.Trimesh:
    m = _subdivide_for_lod(mesh, iterations=subdiv) if subdiv > 0 else mesh.copy()
    m.visual = trimesh.visual.TextureVisuals(material=mat)
    return m


def _box(
    extents: Tuple[float, float, float],
    center: Tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    subdiv: int = 1,
) -> trimesh.Trimesh:
    m = trimesh.creation.box(extents=extents)
    m.apply_translation(center)
    return _paint(m, mat, subdiv=subdiv)


def _cyl(
    radius: float,
    height: float,
    center: Tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    sections: int = 40,
    subdiv: int = 1,
) -> trimesh.Trimesh:
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    # Cylinder default axis is Z; rotate to stand along Y
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2.0, [1, 0, 0]))
    m.apply_translation(center)
    return _paint(m, mat, subdiv=subdiv)


def _sphere(
    radius: float,
    center: Tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    subdivisions: int = 4,
) -> trimesh.Trimesh:
    m = trimesh.creation.icosphere(subdivisions=subdivisions, radius=radius)
    m.apply_translation(center)
    return _paint(m, mat, subdiv=0)


def _torus(
    major_r: float,
    minor_r: float,
    center: Tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    tilt_x_deg: float = 0.0,
) -> trimesh.Trimesh:
    m = trimesh.creation.torus(
        major_radius=major_r,
        minor_radius=minor_r,
        major_sections=48,
        minor_sections=20,
    )
    m.apply_transform(
        trimesh.transformations.rotation_matrix(
            np.radians(90.0 + tilt_x_deg), [1, 0, 0]
        )
    )
    m.apply_translation(center)
    return _paint(m, mat, subdiv=0)


def _normalize_to_bbox(scene: trimesh.Scene, bbox: BoundingBox3D) -> trimesh.Scene:
    """Scale and shift scene so bottom sits cleanly at y=0 and fits target BoundingBox3D."""
    bounds = scene.bounds
    if bounds is None:
        return scene
    cur_size = np.maximum(bounds[1] - bounds[0], 1e-4)
    target = np.array([bbox.width, bbox.height, bbox.depth], dtype=np.float64)
    scale = float(np.min(target / cur_size))

    center_x = 0.5 * (bounds[0][0] + bounds[1][0])
    min_y = bounds[0][1]
    center_z = 0.5 * (bounds[0][2] + bounds[1][2])

    tf = np.eye(4)
    tf[:3, :3] *= scale
    tf[0, 3] = -center_x * scale
    tf[1, 3] = -min_y * scale
    tf[2, 3] = -center_z * scale

    normalized = trimesh.Scene()
    for name, geom in scene.geometry.items():
        g = geom.copy()
        g.apply_transform(tf)
        normalized.add_geometry(g, node_name=name, geom_name=name)
    return normalized


class ProceduralPBRGenerator:
    """High-detail multi-part PBR asset synthesizer (zero GPU required)."""

    def generate(self, obj: PlannedObject) -> trimesh.Scene:
        cat = obj.category.lower()
        w, h, d = obj.bbox.width, obj.bbox.height, obj.bbox.depth
        scene = trimesh.Scene()

        dark_metal = _pbr_material("dark_metal", (38, 44, 58, 255), metallic=0.82, roughness=0.28)
        brushed_alu = _pbr_material("brushed_alu", (145, 158, 178, 255), metallic=0.88, roughness=0.24)
        walnut_wood = _pbr_material("walnut", (118, 76, 46, 255), metallic=0.05, roughness=0.62)
        matte_ceramic = _pbr_material("ceramic", (232, 224, 212, 255), metallic=0.05, roughness=0.38)
        cyan_glow = _pbr_material("cyan_glow", (24, 224, 255, 255), metallic=0.1, roughness=0.2, emissive=(0, 210, 255))
        magenta_glow = _pbr_material("magenta_glow", (255, 58, 180, 255), metallic=0.1, roughness=0.2, emissive=(245, 40, 165))
        amber_glow = _pbr_material("amber_glow", (255, 178, 72, 255), metallic=0.1, roughness=0.25, emissive=(255, 145, 45))
        mars_orange = _pbr_material("mars_surface", (214, 92, 52, 255), metallic=0.15, roughness=0.45, emissive=(160, 52, 22))
        pine_green = _pbr_material("pine_green", (46, 118, 66, 255), metallic=0.02, roughness=0.78)
        fabric_slate = _pbr_material("fabric_slate", (56, 62, 78, 255), metallic=0.05, roughness=0.85)
        cast_iron = _pbr_material("cast_iron", (42, 42, 46, 255), metallic=0.65, roughness=0.58)

        if cat == "desk":
            is_zen = "tea" in obj.id or "walnut" in obj.name.lower()
            is_mars = "command" in obj.id or "mars" in obj.name.lower()
            top_mat = walnut_wood if is_zen else dark_metal
            leg_mat = walnut_wood if is_zen else brushed_alu
            top_t = h * 0.09
            scene.add_geometry(_box((w, top_t, d), (0, h - top_t / 2, 0), top_mat, subdiv=2), node_name="tabletop")
            if not is_zen:
                strip_mat = amber_glow if is_mars else cyan_glow
                scene.add_geometry(_box((w * 0.96, top_t * 0.28, 0.015), (0, h - top_t * 0.5, d * 0.502), strip_mat, subdiv=1), node_name="led_edge")
            leg_h = h - top_t
            leg_w = min(w, d) * 0.07
            for sx in (-1, 1):
                for sz in (-1, 1):
                    scene.add_geometry(
                        _box((leg_w, leg_h, leg_w), (sx * (w * 0.44), leg_h / 2, sz * (d * 0.40)), leg_mat, subdiv=1),
                        node_name=f"leg_{sx}_{sz}",
                    )
            scene.add_geometry(_box((w * 0.86, leg_w * 0.7, leg_w * 0.7), (0, leg_h * 0.25, -d * 0.36), leg_mat, subdiv=1), node_name="crossbar")

        elif cat == "monitor":
            panel_h = h * 0.72
            stand_h = h * 0.28
            # Curved 3-segment ultrawide display
            seg_w = w / 3.05
            for idx, (ox, oz, yaw) in enumerate([(-seg_w * 0.96, 0.03, 12.0), (0.0, 0.0, 0.0), (seg_w * 0.96, 0.03, -12.0)]):
                bezel = trimesh.creation.box(extents=(seg_w, panel_h, 0.028))
                bezel.apply_transform(trimesh.transformations.rotation_matrix(np.radians(yaw), [0, 1, 0]))
                bezel.apply_translation((ox, stand_h + panel_h / 2, oz))
                scene.add_geometry(_paint(bezel, dark_metal, subdiv=1), node_name=f"bezel_{idx}")

                scr = trimesh.creation.box(extents=(seg_w * 0.93, panel_h * 0.88, 0.01))
                scr.apply_transform(trimesh.transformations.rotation_matrix(np.radians(yaw), [0, 1, 0]))
                scr.apply_translation((ox, stand_h + panel_h / 2, oz + 0.014))
                scene.add_geometry(_paint(scr, cyan_glow, subdiv=1), node_name=f"screen_{idx}")
            scene.add_geometry(_cyl(0.028, stand_h * 1.1, (0, stand_h * 0.55, -0.02), brushed_alu), node_name="stand_neck")
            scene.add_geometry(_box((w * 0.34, 0.02, d * 0.85), (0, 0.01, 0.0), brushed_alu, subdiv=1), node_name="stand_base")

        elif cat == "keyboard":
            scene.add_geometry(_box((w, h * 0.55, d), (0, h * 0.275, 0), dark_metal, subdiv=1), node_name="chassis")
            scene.add_geometry(_box((w * 0.96, h * 0.14, d * 0.94), (0, h * 0.56, 0), magenta_glow, subdiv=1), node_name="rgb_plate")
            rows, cols = 4, 10
            kw, kd = (w * 0.86) / cols, (d * 0.78) / rows
            for r in range(rows):
                for c in range(cols):
                    kx = -w * 0.43 + (c + 0.5) * kw
                    kz = -d * 0.39 + (r + 0.5) * kd
                    scene.add_geometry(
                        _box((kw * 0.82, h * 0.35, kd * 0.82), (kx, h * 0.78, kz), brushed_alu, subdiv=0),
                        node_name=f"key_{r}_{c}",
                    )

        elif cat in ("hologram", "planet_hologram"):
            is_mars = cat == "planet_hologram"
            core_mat = mars_orange if is_mars else cyan_glow
            ring_mat = amber_glow if is_mars else magenta_glow
            scene.add_geometry(_cyl(w * 0.42, h * 0.16, (0, h * 0.08, 0), dark_metal, sections=48), node_name="emitter_base")
            scene.add_geometry(_cyl(w * 0.30, h * 0.06, (0, h * 0.18, 0), brushed_alu, sections=48), node_name="emitter_ring")
            scene.add_geometry(_sphere(min(w, d) * 0.28, (0, h * 0.62, 0), core_mat, subdivisions=4), node_name="holo_core")
            scene.add_geometry(_torus(min(w, d) * 0.40, 0.009, (0, h * 0.62, 0), ring_mat, tilt_x_deg=24.0), node_name="orbit_ring_1")
            scene.add_geometry(_torus(min(w, d) * 0.45, 0.007, (0, h * 0.62, 0), cyan_glow, tilt_x_deg=-35.0), node_name="orbit_ring_2")

        elif cat in ("lamp", "lantern", "floor_lamp"):
            glow = amber_glow if cat != "lamp" else cyan_glow
            scene.add_geometry(_cyl(w * 0.36, h * 0.08, (0, h * 0.04, 0), dark_metal), node_name="lamp_base")
            scene.add_geometry(_cyl(w * 0.06, h * 0.65, (0, h * 0.38, 0), brushed_alu), node_name="lamp_stem")
            scene.add_geometry(_cyl(w * 0.42, h * 0.34, (0, h * 0.78, 0), glow, sections=48), node_name="lamp_shade")

        elif cat in ("teapot", "mug", "cup"):
            body_mat = cast_iron if cat == "teapot" else matte_ceramic
            scene.add_geometry(_sphere(min(w, d) * 0.40, (0, h * 0.42, 0), body_mat, subdivisions=4), node_name="vessel_body")
            scene.add_geometry(_cyl(min(w, d) * 0.24, h * 0.12, (0, h * 0.78, 0), brushed_alu), node_name="vessel_lid")
            scene.add_geometry(_torus(min(w, d) * 0.34, 0.012, (0, h * 0.64, 0), dark_metal, tilt_x_deg=90.0), node_name="vessel_handle")

        elif cat == "bonsai":
            scene.add_geometry(_box((w * 0.65, h * 0.24, d * 0.65), (0, h * 0.12, 0), cast_iron, subdiv=2), node_name="bonsai_pot")
            scene.add_geometry(_cyl(w * 0.07, h * 0.45, (0, h * 0.42, 0), walnut_wood, sections=32), node_name="trunk")
            scene.add_geometry(_sphere(w * 0.26, (-w * 0.14, h * 0.72, 0.02), pine_green, subdivisions=3), node_name="canopy_l")
            scene.add_geometry(_sphere(w * 0.28, (w * 0.12, h * 0.80, -0.02), pine_green, subdivisions=3), node_name="canopy_r")
            scene.add_geometry(_sphere(w * 0.22, (0.0, h * 0.88, 0.04), pine_green, subdivisions=3), node_name="canopy_top")

        elif cat == "chair":
            scene.add_geometry(_cyl(w * 0.38, 0.06, (0, 0.04, 0), brushed_alu), node_name="wheel_base")
            scene.add_geometry(_cyl(0.04, h * 0.35, (0, h * 0.22, 0), dark_metal), node_name="piston")
            scene.add_geometry(_box((w * 0.78, 0.09, d * 0.76), (0, h * 0.42, 0), fabric_slate, subdiv=2), node_name="seat")
            scene.add_geometry(_box((w * 0.74, h * 0.54, 0.09), (0, h * 0.72, -d * 0.34), fabric_slate, subdiv=2), node_name="backrest")
            scene.add_geometry(_box((w * 0.40, 0.03, 0.02), (0, h * 0.90, -d * 0.28), cyan_glow, subdiv=1), node_name="chair_accent")

        elif cat in ("pc_tower", "crate"):
            scene.add_geometry(_box((w, h, d), (0, h * 0.5, 0), dark_metal, subdiv=2), node_name="enclosure")
            scene.add_geometry(_box((w * 0.84, h * 0.74, 0.02), (0, h * 0.5, d * 0.502), cyan_glow if cat == "pc_tower" else amber_glow, subdiv=1), node_name="front_glow")
            for idx in range(3):
                scene.add_geometry(_torus(w * 0.24, 0.012, (0, h * (0.24 + idx * 0.26), d * 0.49), magenta_glow, tilt_x_deg=0.0), node_name=f"fan_{idx}")

        elif cat in ("radar", "canister"):
            scene.add_geometry(_cyl(w * 0.34, h * 0.65, (0, h * 0.325, 0), brushed_alu, sections=48), node_name="body_cyl")
            scene.add_geometry(_sphere(w * 0.34, (0, h * 0.66, 0), amber_glow if cat == "canister" else cyan_glow, subdivisions=4), node_name="dome_top")
            scene.add_geometry(_torus(w * 0.42, 0.015, (0, h * 0.50, 0), dark_metal, tilt_x_deg=15.0), node_name="collar_ring")

        elif cat == "cushion":
            scene.add_geometry(_cyl(w * 0.46, h * 0.85, (0, h * 0.45, 0), fabric_slate, sections=48, subdiv=1), node_name="zabuton")
            scene.add_geometry(_torus(w * 0.44, h * 0.22, (0, h * 0.45, 0), matte_ceramic, tilt_x_deg=0.0), node_name="piping")

        else:
            scene.add_geometry(_sphere(min(w, h, d) * 0.45, (0, h * 0.5, 0), brushed_alu, subdivisions=4), node_name="generic_core")
            scene.add_geometry(_torus(min(w, d) * 0.44, 0.015, (0, h * 0.5, 0), cyan_glow), node_name="generic_ring")

        return _normalize_to_bbox(scene, obj.bbox)


class Neural3DGenerator:
    """Colab Pro+ A100 Neural 3D Generator (FLUX.1-schnell -> Hunyuan3D-2 / TRELLIS).

    Automatically falls back to ProceduralPBRGenerator when CUDA or neural weights
    are unavailable (e.g., local CPU dev or CI tests).
    """

    def __init__(
        self,
        backend: str = "auto",
        vram_manager: Optional[VramBudgetManager] = None,
        work_dir: Optional[Path] = None,
    ) -> None:
        self.backend = backend
        self.vram = vram_manager or VramBudgetManager()
        self.work_dir = work_dir or Path("/tmp/spatialforge_cache")
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self._procedural = ProceduralPBRGenerator()
        self._t2i_pipe = None
        self._shape_pipe = None
        self._tex_pipe = None

    def _cuda_ready(self) -> bool:
        return bool(self.vram.detect_hardware().get("cuda_available"))

    def _generate_reference_image(self, prompt: str, out_path: Path) -> Optional[Path]:
        """Stage 1 on Colab A100: Open-source FLUX.1-schnell concept art on clean studio backdrop."""
        try:
            import torch
            from diffusers import FluxPipeline

            self.vram.acquire_exclusive("flux_t2i")
            if self._t2i_pipe is None:
                self._t2i_pipe = FluxPipeline.from_pretrained(
                    "black-forest-labs/FLUX.1-schnell",
                    torch_dtype=torch.bfloat16,
                )
                self._t2i_pipe.enable_model_cpu_offload()
                self.vram.register_slot("flux_t2i", self._unload_t2i)

            styled_prompt = (
                f"3D product asset of {prompt}, isolated single object centered on pure white background, "
                "studio PBR lighting, crisp geometry, orthographic 3/4 view, no text, no watermark"
            )
            image = self._t2i_pipe(
                styled_prompt,
                num_inference_steps=4,
                guidance_scale=0.0,
                height=768,
                width=768,
            ).images[0]
            image.save(out_path)
            return out_path
        except Exception:
            return None

    def _unload_t2i(self) -> None:
        self._t2i_pipe = None

    def _generate_hunyuan3d(self, image_path: Path, out_glb: Path) -> Optional[trimesh.Scene]:
        """Stage 2 on Colab A100: Open-source Tencent Hunyuan3D-2 mesh + PBR texture synthesis."""
        try:
            from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
            from hy3dgen.texgen import Hunyuan3DPaintPipeline

            self.vram.acquire_exclusive("hunyuan3d")
            if self._shape_pipe is None:
                self._shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
                    "tencent/Hunyuan3D-2", subfolder="hunyuan3d-dit-v2-0"
                )
                self._tex_pipe = Hunyuan3DPaintPipeline.from_pretrained(
                    "tencent/Hunyuan3D-2", subfolder="hunyuan3d-paint-v2-0"
                )
                self.vram.register_slot("hunyuan3d", self._unload_3d)

            mesh = self._shape_pipe(image=str(image_path))[0]
            mesh = self._tex_pipe(mesh, image=str(image_path))
            mesh.export(str(out_glb))
            loaded = trimesh.load(str(out_glb))
            return loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene(loaded)
        except Exception:
            return None

    def _unload_3d(self) -> None:
        self._shape_pipe = None
        self._tex_pipe = None

    def generate(self, obj: PlannedObject) -> Tuple[trimesh.Scene, str]:
        """Return (3D Scene normalized to obj.bbox, backend_name_used)."""
        if self.backend in ("auto", "hunyuan3d", "trellis") and self._cuda_ready():
            img_path = self.work_dir / f"{obj.id}_ref.png"
            glb_path = self.work_dir / f"{obj.id}_neural.glb"
            ref = self._generate_reference_image(obj.prompt, img_path)
            if ref is not None:
                neural_scene = self._generate_hunyuan3d(ref, glb_path)
                if neural_scene is not None:
                    return _normalize_to_bbox(neural_scene, obj.bbox), "hunyuan3d-2"

        return self._procedural.generate(obj), "procedural-pbr"
