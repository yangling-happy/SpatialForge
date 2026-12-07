"""A100 / L4 GPU VRAM Budget & Model Lifecycle Manager.

Coordinates multi-model execution inside a single Colab Pro+ GPU (40GB A100 / 24GB L4)
so Spatial-LLM (Qwen2.5-3B), Flux.1, and Hunyuan3D-2 / TRELLIS never collide into OOM.
"""

from __future__ import annotations

import contextlib
import gc
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class VramSnapshot:
    stage: str
    allocated_mb: float
    reserved_mb: float
    total_mb: float
    device_name: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "allocated_mb": round(self.allocated_mb, 1),
            "reserved_mb": round(self.reserved_mb, 1),
            "total_mb": round(self.total_mb, 1),
            "device_name": self.device_name,
            "timestamp": round(self.timestamp, 3),
        }


class VramBudgetManager:
    """Tracks GPU memory and enforces exclusive residency for heavy generative models."""

    def __init__(self, max_vram_utilization: float = 0.88) -> None:
        self.max_vram_utilization = max_vram_utilization
        self._active_slot: str | None = None
        self._unload_hooks: dict[str, Callable[[], None]] = {}
        self.history: list[VramSnapshot] = []

    def detect_hardware(self) -> dict[str, Any]:
        try:
            import torch

            if torch.cuda.is_available():
                props = torch.cuda.get_device_properties(0)
                return {
                    "cuda_available": True,
                    "device_name": props.name,
                    "total_vram_gb": round(props.total_memory / (1024**3), 2),
                    "compute_capability": f"{props.major}.{props.minor}",
                }
        except Exception:
            pass
        return {
            "cuda_available": False,
            "device_name": "CPU (Offline / Local Mode)",
            "total_vram_gb": 0.0,
            "compute_capability": "N/A",
        }

    def snapshot(self, stage: str) -> VramSnapshot:
        try:
            import torch

            if torch.cuda.is_available():
                alloc = torch.cuda.memory_allocated(0) / (1024**2)
                res = torch.cuda.memory_reserved(0) / (1024**2)
                total = torch.cuda.get_device_properties(0).total_memory / (1024**2)
                name = torch.cuda.get_device_name(0)
                snap = VramSnapshot(stage, alloc, res, total, name)
                self.history.append(snap)
                return snap
        except Exception:
            pass
        snap = VramSnapshot(stage, 0.0, 0.0, 0.0, "CPU")
        self.history.append(snap)
        return snap

    def register_slot(self, slot_name: str, unload_fn: Callable[[], None]) -> None:
        self._unload_hooks[slot_name] = unload_fn

    def acquire_exclusive(self, slot_name: str) -> VramSnapshot:
        """Evict any other heavy resident model before activating `slot_name`."""
        if self._active_slot and self._active_slot != slot_name:
            unload_fn = self._unload_hooks.get(self._active_slot)
            if unload_fn is not None:
                unload_fn()
            self.release_cuda_cache()
        self._active_slot = slot_name
        return self.snapshot(f"acquire:{slot_name}")

    def release_all(self) -> VramSnapshot:
        for unload_fn in self._unload_hooks.values():
            with contextlib.suppress(Exception):
                unload_fn()
        self._active_slot = None
        self.release_cuda_cache()
        return self.snapshot("release_all")

    @staticmethod
    def release_cuda_cache() -> None:
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
        except Exception:
            pass
