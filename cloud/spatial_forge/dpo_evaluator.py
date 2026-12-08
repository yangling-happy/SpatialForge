"""Physics-Aware Reward Scorer & DPO Preference Pair Builder for Spatial-LLM.

Scores generated 3D layouts using deterministic geometric/physical verification
(JSON schema validity, AABB zero-collision, support grounding, room bounds,
and spatial spread) and builds chosen/rejected preference pairs for trl.DPOTrainer.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

from .collision import compute_object_aabb, diagnose_layout, resolve_layout_collisions
from .dataset_builder import SYSTEM_PROMPT, _archetype_templates
from .schemas import BoundingBox3D, PlannedObject, PlannedScene, Transform3D, Vec3


@dataclass(frozen=True)
class LayoutRewardBreakdown:
    schema_score: float
    collision_score: float
    grounding_score: float
    bounds_score: float
    spatial_balance_score: float
    total_reward: float

    def to_dict(self) -> dict[str, float]:
        return {
            "schema_score": self.schema_score,
            "collision_score": self.collision_score,
            "grounding_score": self.grounding_score,
            "bounds_score": self.bounds_score,
            "spatial_balance_score": self.spatial_balance_score,
            "total_reward": self.total_reward,
        }


def score_layout_reward(scene: PlannedScene) -> LayoutRewardBreakdown:
    """Compute a normalized [0.0, 1.0] physics reward for RLHF / DPO / GRPO."""
    diag = diagnose_layout(scene)
    n = max(1, len(scene.objects))

    collision_score = max(0.0, 1.0 - 0.35 * diag.collision_count)
    grounding_score = max(0.0, 1.0 - len(diag.floating_objects) / n)
    bounds_score = max(0.0, 1.0 - len(diag.out_of_bounds_objects) / n)

    # Spatial balance: reward non-degenerate center-of-mass spread across XZ plane
    aabbs = [compute_object_aabb(o) for o in scene.objects]
    if len(aabbs) >= 2:
        xs = [b.center_x for b in aabbs]
        zs = [b.center_z for b in aabbs]
        spread = (max(xs) - min(xs)) + (max(zs) - min(zs))
        spatial_balance = min(1.0, spread / 2.2)
    else:
        spatial_balance = 0.5

    total = (
        0.20 * 1.0
        + 0.35 * collision_score
        + 0.25 * grounding_score
        + 0.10 * bounds_score
        + 0.10 * spatial_balance
    )
    return LayoutRewardBreakdown(
        schema_score=1.0,
        collision_score=round(collision_score, 4),
        grounding_score=round(grounding_score, 4),
        bounds_score=round(bounds_score, 4),
        spatial_balance_score=round(spatial_balance, 4),
        total_reward=round(total, 4),
    )


def build_dpo_preference_dataset(
    output_path: Path,
    num_pairs: int = 120,
    seed: int = 101,
) -> dict:
    """Generate (prompt, chosen, rejected) DPO JSONL pairs with physics reward margins."""
    rng = random.Random(seed)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    templates = _archetype_templates()

    chosen_rewards: list[float] = []
    rejected_rewards: list[float] = []

    with output_path.open("w", encoding="utf-8") as f:
        for i in range(num_pairs):
            tpl = templates[i % len(templates)]
            prompt = rng.choice(tpl["prompts"])
            room_w, room_h, room_d = tpl["room"]
            desk_id, desk_name, (dw, dh, dd) = tpl["desk"]

            noisy_objs = [
                PlannedObject(
                    id=desk_id,
                    name=desk_name,
                    category="desk",
                    prompt=desk_name,
                    support_surface="floor",
                    transform=Transform3D(position=Vec3(x=0.0, y=round(rng.uniform(-0.08, 0.14), 3), z=0.0)),
                    bbox=BoundingBox3D(width=dw, height=dh, depth=dd),
                )
            ]
            for oid, name, cat, (w, h, d), (ox, oz), tags in tpl["items"]:
                noisy_objs.append(
                    PlannedObject(
                        id=oid,
                        name=name,
                        category=cat,
                        prompt=name,
                        support_surface=desk_id,
                        transform=Transform3D(
                            position=Vec3(
                                x=round(ox * 0.3 + rng.uniform(-0.14, 0.14), 3),
                                y=round(dh + rng.uniform(-0.10, 0.22), 3),
                                z=round(oz * 0.3 + rng.uniform(-0.10, 0.10), 3),
                            )
                        ),
                        bbox=BoundingBox3D(width=w, height=h, depth=d),
                        tags=tags,
                    )
                )

            rejected_scene = PlannedScene(
                scene_id=f"dpo_{i:03d}",
                title=desk_name,
                prompt=prompt,
                lighting=tpl["lighting"],
                room_bounds=BoundingBox3D(width=room_w, height=room_h, depth=room_d),
                objects=noisy_objs,
            )
            chosen_scene, _, _ = resolve_layout_collisions(rejected_scene)

            r_chosen = score_layout_reward(chosen_scene).total_reward
            r_rejected = score_layout_reward(rejected_scene).total_reward
            chosen_rewards.append(r_chosen)
            rejected_rewards.append(r_rejected)

            record = {
                "prompt": f"{SYSTEM_PROMPT}\n\nUser: {prompt}",
                "chosen": chosen_scene.model_dump_json(),
                "rejected": rejected_scene.model_dump_json(),
                "reward_chosen": r_chosen,
                "reward_rejected": r_rejected,
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return {
        "pairs": num_pairs,
        "avg_chosen_reward": round(sum(chosen_rewards) / max(1, len(chosen_rewards)), 4),
        "avg_rejected_reward": round(sum(rejected_rewards) / max(1, len(rejected_rewards)), 4),
        "avg_reward_margin": round(
            (sum(chosen_rewards) - sum(rejected_rewards)) / max(1, len(chosen_rewards)), 4
        ),
    }
