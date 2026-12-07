"""Synthetic 3D Spatial Layout Dataset Builder & Evaluator for Qwen2.5-3B QLoRA.

Generates ChatML JSONL pairs (prompt -> physically valid PlannedScene JSON)
and evaluates raw vs solver-refined layouts to produce quantitative benchmarks.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from .collision import diagnose_layout, resolve_layout_collisions
from .schemas import (
    BoundingBox3D,
    LightingPreset,
    PlannedObject,
    PlannedScene,
    Transform3D,
    Vec3,
)

SYSTEM_PROMPT = (
    "You are SpatialForge-Planner, a 3D spatial layout AI. "
    "Given a scene description, output ONLY a valid JSON object matching PlannedScene "
    "with non-overlapping 3D bounding boxes, grounded support_surface references "
    "('floor' or parent object id), and realistic metric dimensions (meters)."
)


def _archetype_templates() -> List[Dict]:
    return [
        {
            "key": "cyberpunk_desk",
            "prompts": [
                "A cyberpunk developer workstation with ultrawide monitor, mechanical keyboard, neon desk lamp, and holographic core",
                "赛博朋克风格的极客工作台，配有带鱼屏显示器、机械键盘、霓虹台灯和全息投影核心",
                "Neon-lit futuristic coding desk setup with dual speakers, curved display, and cyber terminal",
            ],
            "lighting": LightingPreset.CYBERPUNK,
            "room": (4.4, 3.0, 3.6),
            "desk": ("cyber_desk", "Cyberpunk Steel Desk", (2.1, 0.76, 0.95)),
            "items": [
                ("ultrawide_monitor", "Curved Ultrawide Monitor", "monitor", (0.86, 0.42, 0.22), (0.0, -0.22), ["monitor", "screen", "display", "显示器", "屏幕"]),
                ("mech_keyboard", "RGB Mechanical Keyboard", "keyboard", (0.42, 0.05, 0.16), (-0.05, 0.18), ["keyboard", "mechanical", "键盘", "机械键盘"]),
                ("holo_projector", "Holographic Core Projector", "hologram", (0.28, 0.34, 0.28), (-0.68, -0.05), ["hologram", "projector", "全息", "投影"]),
                ("neon_lamp", "Articulated Neon Desk Lamp", "lamp", (0.24, 0.52, 0.24), (0.72, -0.15), ["lamp", "light", "台灯", "灯"]),
                ("cyber_mug", "Thermal Coffee Mug", "mug", (0.11, 0.13, 0.11), (0.48, 0.22), ["mug", "coffee", "杯子", "咖啡"]),
            ],
            "floor_extras": [
                ("ergo_chair", "Ergonomic Gaming Chair", "chair", (0.66, 1.18, 0.66), (0.0, 0.98), ["chair", "seat", "椅子", "电竞椅"]),
                ("server_tower", "Mini AI Compute Tower", "pc_tower", (0.28, 0.56, 0.48), (1.35, -0.15), ["tower", "gpu", "pc", "主机", "显卡"]),
            ],
        },
        {
            "key": "zen_tea_room",
            "prompts": [
                "A minimalist Japanese zen tea room with low walnut table, cast-iron teapot, teacup set, ceramic lamp, and bonsai",
                "极简日式禅意茶室，配胡桃木矮桌、铸铁茶壶、茶杯组、纸艺台灯和松柏盆景",
                "Warm tranquil wabi-sabi tea corner with bonsai tree, stone lantern, and wooden tea table",
            ],
            "lighting": LightingPreset.ZEN_DAYLIGHT,
            "room": (4.6, 2.9, 4.0),
            "desk": ("tea_table", "Low Walnut Tea Table", (1.65, 0.42, 0.95)),
            "items": [
                ("iron_teapot", "Cast-Iron Tetsubin Teapot", "teapot", (0.24, 0.20, 0.24), (-0.08, -0.04), ["teapot", "tea", "茶壶", "铁壶"]),
                ("bonsai_tree", "Sculpted Pine Bonsai", "bonsai", (0.36, 0.44, 0.32), (-0.54, -0.12), ["bonsai", "plant", "tree", "盆景", "绿植"]),
                ("paper_lantern", "Washi Paper Table Lamp", "lantern", (0.24, 0.36, 0.24), (0.56, -0.14), ["lantern", "lamp", "灯", "纸灯"]),
                ("tea_cup_set", "Handcrafted Matcha Bowl", "cup", (0.14, 0.10, 0.14), (0.26, 0.18), ["cup", "bowl", "matcha", "茶杯", "抹茶"]),
            ],
            "floor_extras": [
                ("floor_cushion_l", "Tatami Zabuton Cushion Left", "cushion", (0.58, 0.10, 0.58), (-0.42, 0.92), ["cushion", "tatami", "坐垫", "蒲团"]),
                ("floor_cushion_r", "Tatami Zabuton Cushion Right", "cushion", (0.58, 0.10, 0.58), (0.42, 0.92), ["cushion", "tatami", "坐垫"]),
                ("shoji_screen", "Minimalist Bamboo Floor Lamp", "floor_lamp", (0.34, 1.38, 0.34), (-1.35, -0.45), ["screen", "lamp", "落地灯"]),
            ],
        },
        {
            "key": "mars_console",
            "prompts": [
                "A Mars orbital command console with planetary hologram globe, telemetry screen, radar dish, and oxygen canisters",
                "火星基地轨道指挥台，带行星全息仪、遥测控制屏、通讯雷达和供氧罐",
                "Sci-fi planetary research station desk with holographic Mars map and telemetry terminal",
            ],
            "lighting": LightingPreset.MARS_ORBIT,
            "room": (5.0, 3.2, 4.2),
            "desk": ("command_console", "Orbital Command Console", (2.25, 0.84, 1.05)),
            "items": [
                ("mars_globe", "Holographic Mars Globe", "planet_hologram", (0.44, 0.52, 0.44), (0.0, -0.05), ["mars", "globe", "planet", "hologram", "火星", "全息"]),
                ("telemetry_screen", "Telemetry Diagnostics Monitor", "monitor", (0.70, 0.38, 0.18), (-0.68, -0.20), ["telemetry", "screen", "monitor", "屏幕", "遥测"]),
                ("comms_relay", "Subspace Mini Radar Array", "radar", (0.34, 0.44, 0.34), (0.74, -0.18), ["radar", "comms", "antenna", "雷达", "天线"]),
                ("control_pad", "Tactile Flight Control Deck", "keyboard", (0.46, 0.08, 0.22), (0.0, 0.28), ["control", "pad", "deck", "控制台", "键盘"]),
            ],
            "floor_extras": [
                ("o2_canister", "Pressurized Oxygen Canister", "canister", (0.36, 0.96, 0.36), (-1.45, -0.10), ["oxygen", "canister", "tank", "氧气罐"]),
                ("rover_crate", "Mars Sample Containment Crate", "crate", (0.54, 0.44, 0.42), (1.42, 0.15), ["crate", "sample", "box", "样本箱"]),
            ],
        },
    ]


def build_training_dataset(
    output_dir: Path,
    num_train: int = 180,
    num_eval: int = 30,
    seed: int = 42,
) -> Tuple[Path, Path]:
    """Generate ChatML JSONL train/eval splits with physically verified layouts."""
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    templates = _archetype_templates()

    def make_sample(idx: int) -> Dict:
        tpl = templates[idx % len(templates)]
        prompt = rng.choice(tpl["prompts"])
        room_w, room_h, room_d = tpl["room"]
        desk_id, desk_name, (dw, dh, dd) = tpl["desk"]

        # Slight randomized variations for training diversity
        scale_jitter = round(rng.uniform(0.95, 1.06), 3)
        desk_obj = PlannedObject(
            id=desk_id,
            name=desk_name,
            category="desk",
            prompt=f"High-detail PBR 3D asset of {desk_name}",
            description=f"Primary supporting surface: {desk_name}",
            support_surface="floor",
            transform=Transform3D(
                position=Vec3(x=0.0, y=0.0, z=round(rng.uniform(-0.15, 0.05), 3)),
                rotation_deg=Vec3(x=0.0, y=0.0, z=0.0),
                scale=Vec3(x=scale_jitter, y=1.0, z=scale_jitter),
            ),
            bbox=BoundingBox3D(width=dw, height=dh, depth=dd),
            tags=["desk", "table", "桌子", "控制台"],
        )

        objects: List[PlannedObject] = [desk_obj]
        for oid, name, cat, (w, h, d), (ox, oz), tags in tpl["items"]:
            objects.append(
                PlannedObject(
                    id=oid,
                    name=name,
                    category=cat,
                    prompt=f"High-detail PBR 3D asset of {name}",
                    description=name,
                    support_surface=desk_id,
                    transform=Transform3D(
                        position=Vec3(
                            x=round(ox + rng.uniform(-0.06, 0.06), 3),
                            y=dh,
                            z=round(oz + rng.uniform(-0.04, 0.04), 3),
                        ),
                        rotation_deg=Vec3(
                            x=0.0, y=round(rng.uniform(-12.0, 12.0), 1), z=0.0
                        ),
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
                    prompt=f"High-detail PBR 3D asset of {name}",
                    description=name,
                    support_surface="floor",
                    transform=Transform3D(
                        position=Vec3(
                            x=round(ox + rng.uniform(-0.08, 0.08), 3),
                            y=0.0,
                            z=round(oz + rng.uniform(-0.08, 0.08), 3),
                        ),
                        rotation_deg=Vec3(
                            x=0.0, y=round(rng.uniform(-18.0, 18.0), 1), z=0.0
                        ),
                    ),
                    bbox=BoundingBox3D(width=w, height=h, depth=d),
                    tags=tags,
                )
            )

        scene = PlannedScene(
            scene_id=f"{tpl['key']}_{idx:03d}",
            title=desk_name,
            prompt=prompt,
            lighting=tpl["lighting"],
            room_bounds=BoundingBox3D(width=room_w, height=room_h, depth=room_d),
            objects=objects,
        )
        resolved, _, _ = resolve_layout_collisions(scene)
        return {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": resolved.model_dump_json()},
            ]
        }

    train_path = output_dir / "spatial_layout_train.jsonl"
    eval_path = output_dir / "spatial_layout_eval.jsonl"

    with train_path.open("w", encoding="utf-8") as f:
        for i in range(num_train):
            f.write(json.dumps(make_sample(i), ensure_ascii=False) + "\n")

    with eval_path.open("w", encoding="utf-8") as f:
        for i in range(num_train, num_train + num_eval):
            f.write(json.dumps(make_sample(i), ensure_ascii=False) + "\n")

    return train_path, eval_path


def run_collision_solver_benchmark(num_trials: int = 50, seed: int = 7) -> Dict:
    """Simulate noisy raw LLM coordinates and measure solver repair efficacy."""
    rng = random.Random(seed)
    templates = _archetype_templates()

    before_collisions = 0
    after_collisions = 0
    before_floating = 0
    after_floating = 0
    before_valid = 0
    after_valid = 0

    for i in range(num_trials):
        tpl = templates[i % len(templates)]
        room_w, room_h, room_d = tpl["room"]
        desk_id, desk_name, (dw, dh, dd) = tpl["desk"]

        objects = [
            PlannedObject(
                id=desk_id,
                name=desk_name,
                category="desk",
                prompt=desk_name,
                support_surface="floor",
                transform=Transform3D(position=Vec3(x=0.0, y=rng.uniform(-0.08, 0.12), z=0.0)),
                bbox=BoundingBox3D(width=dw, height=dh, depth=dd),
            )
        ]
        # Inject realistic un-tuned LLM placement noise (overlapping XZ + floating Y)
        for oid, name, cat, (w, h, d), (ox, oz), tags in tpl["items"]:
            objects.append(
                PlannedObject(
                    id=oid,
                    name=name,
                    category=cat,
                    prompt=name,
                    support_surface=desk_id,
                    transform=Transform3D(
                        position=Vec3(
                            x=ox * 0.35 + rng.uniform(-0.18, 0.18),
                            y=dh + rng.uniform(-0.12, 0.25),
                            z=oz * 0.35 + rng.uniform(-0.12, 0.12),
                        )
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
                    prompt=name,
                    support_surface="floor",
                    transform=Transform3D(
                        position=Vec3(
                            x=ox * 0.45 + rng.uniform(-0.25, 0.25),
                            y=rng.uniform(-0.05, 0.18),
                            z=oz * 0.45 + rng.uniform(-0.25, 0.25),
                        )
                    ),
                    bbox=BoundingBox3D(width=w, height=h, depth=d),
                    tags=tags,
                )
            )

        noisy_scene = PlannedScene(
            scene_id=f"trial_{i:02d}",
            title=desk_name,
            prompt=tpl["prompts"][0],
            lighting=tpl["lighting"],
            room_bounds=BoundingBox3D(width=room_w, height=room_h, depth=room_d),
            objects=objects,
        )

        _, diag_before, diag_after = resolve_layout_collisions(noisy_scene)
        before_collisions += diag_before.collision_count
        after_collisions += diag_after.collision_count
        before_floating += len(diag_before.floating_objects)
        after_floating += len(diag_after.floating_objects)
        if diag_before.collision_count == 0 and len(diag_before.floating_objects) == 0:
            before_valid += 1
        if diag_after.collision_count == 0 and len(diag_after.floating_objects) == 0:
            after_valid += 1

    return {
        "trials": num_trials,
        "raw_llm_simulated": {
            "total_collisions": before_collisions,
            "avg_collisions_per_scene": round(before_collisions / num_trials, 2),
            "total_floating_objects": before_floating,
            "zero_defect_rate_pct": round(100.0 * before_valid / num_trials, 1),
        },
        "after_spatial_solver": {
            "total_collisions": after_collisions,
            "avg_collisions_per_scene": round(after_collisions / num_trials, 2),
            "total_floating_objects": after_floating,
            "zero_defect_rate_pct": round(100.0 * after_valid / num_trials, 1),
        },
    }
