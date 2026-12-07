"""Spatial-LLM Planner Agent.

Supports two execution backends:
1. `qwen_lora`: Loads Qwen2.5-3B-Instruct (+ optional QLoRA adapter) on Colab A100/L4.
2. `deterministic`: Fast zero-GPU semantic planner for offline/local execution & CI.

Every planned scene passes through `resolve_layout_collisions()` to guarantee
physical grounding and zero AABB interpenetration.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Optional, Tuple

from .collision import LayoutDiagnostics, resolve_layout_collisions
from .dataset_builder import SYSTEM_PROMPT, _archetype_templates
from .schemas import (
    BoundingBox3D,
    LightingPreset,
    PlannedObject,
    PlannedScene,
    Transform3D,
    Vec3,
)


class SpatialPlannerAgent:
    def __init__(
        self,
        model_id: Optional[str] = None,
        lora_adapter_path: Optional[str] = None,
    ) -> None:
        self.model_id = model_id
        self.lora_adapter_path = lora_adapter_path
        self._tokenizer = None
        self._model = None

    def _lazy_load_llm(self) -> bool:
        if self._model is not None:
            return True
        if not self.model_id:
            return False
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            if not torch.cuda.is_available():
                return False

            self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_id,
                torch_dtype=torch.bfloat16,
                device_map="auto",
            )
            if self.lora_adapter_path:
                from peft import PeftModel

                self._model = PeftModel.from_pretrained(
                    self._model, self.lora_adapter_path
                )
            self._model.eval()
            return True
        except Exception:
            return False

    def plan_scene(
        self,
        prompt: str,
        scene_id: Optional[str] = None,
        lighting: Optional[LightingPreset] = None,
    ) -> Tuple[PlannedScene, LayoutDiagnostics, LayoutDiagnostics]:
        """Convert natural language prompt into a physically validated PlannedScene."""
        raw_scene: Optional[PlannedScene] = None
        if self._lazy_load_llm():
            raw_scene = self._plan_with_llm(prompt, scene_id=scene_id, lighting=lighting)

        if raw_scene is None:
            raw_scene = self._plan_deterministic(
                prompt, scene_id=scene_id, lighting=lighting
            )

        return resolve_layout_collisions(raw_scene)

    def _plan_with_llm(
        self,
        prompt: str,
        scene_id: Optional[str],
        lighting: Optional[LightingPreset],
    ) -> Optional[PlannedScene]:
        try:
            import torch

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
            text = self._tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = self._tokenizer([text], return_tensors="pt").to(self._model.device)
            with torch.no_grad():
                out = self._model.generate(
                    **inputs,
                    max_new_tokens=1400,
                    temperature=0.25,
                    do_sample=True,
                )
            decoded = self._tokenizer.decode(
                out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True
            )
            match = re.search(r"\{.*\}", decoded, flags=re.DOTALL)
            if not match:
                return None
            payload = json.loads(match.group(0))
            scene = PlannedScene.model_validate(payload)
            if scene_id:
                scene.scene_id = scene_id
            if lighting:
                scene.lighting = lighting
            return scene
        except Exception:
            return None

    def _plan_deterministic(
        self,
        prompt: str,
        scene_id: Optional[str],
        lighting: Optional[LightingPreset],
    ) -> PlannedScene:
        lower = prompt.lower()
        templates = {t["key"]: t for t in _archetype_templates()}

        if any(k in lower for k in ["tea", "zen", "japan", "bonsai", "茶", "禅", "日式", "盆景"]):
            tpl = templates["zen_tea_room"]
            default_title = "Minimalist Zen Tea Room"
        elif any(k in lower for k in ["mars", "space", "orbit", "radar", "火星", "太空", "星际", "指挥"]):
            tpl = templates["mars_console"]
            default_title = "Mars Orbital Command Console"
        else:
            tpl = templates["cyberpunk_desk"]
            default_title = "Cyberpunk Developer Workstation"

        sid = scene_id or f"{tpl['key']}_{uuid.uuid4().hex[:6]}"
        room_w, room_h, room_d = tpl["room"]
        desk_id, desk_name, (dw, dh, dd) = tpl["desk"]

        objects = [
            PlannedObject(
                id=desk_id,
                name=desk_name,
                category="desk",
                prompt=f"High-detail PBR 3D model of {desk_name}",
                description=f"Primary workstation surface: {desk_name}",
                support_surface="floor",
                transform=Transform3D(position=Vec3(x=0.0, y=0.0, z=-0.05)),
                bbox=BoundingBox3D(width=dw, height=dh, depth=dd),
                tags=["desk", "table", "surface", "桌子", "工作台"],
            )
        ]

        for oid, name, cat, (w, h, d), (ox, oz), tags in tpl["items"]:
            objects.append(
                PlannedObject(
                    id=oid,
                    name=name,
                    category=cat,
                    prompt=f"High-detail PBR 3D model of {name}",
                    description=f"{name} arranged on {desk_name}",
                    support_surface=desk_id,
                    transform=Transform3D(
                        position=Vec3(x=ox, y=dh, z=oz),
                        rotation_deg=Vec3(x=0.0, y=0.0, z=0.0),
                    ),
                    bbox=BoundingBox3D(width=w, height=h, depth=d),
                    tags=tags,
                )
            )

        for oid, name, cat, (w, h, d), (ox, oz), tags in tpl["floor_extras"]:
            objects.append(
                PlannedObject(
                    id=oid,
                    name=name,
                    category=cat,
                    prompt=f"High-detail PBR 3D model of {name}",
                    description=f"{name} positioned around {desk_name}",
                    support_surface="floor",
                    transform=Transform3D(
                        position=Vec3(x=ox, y=0.0, z=oz),
                        rotation_deg=Vec3(x=0.0, y=180.0 if "chair" in oid else 0.0, z=0.0),
                    ),
                    bbox=BoundingBox3D(width=w, height=h, depth=d),
                    tags=tags,
                )
            )

        return PlannedScene(
            scene_id=sid,
            title=default_title,
            prompt=prompt,
            lighting=lighting or tpl["lighting"],
            room_bounds=BoundingBox3D(width=room_w, height=room_h, depth=room_d),
            objects=objects,
        )
