"""Persistent SQLite-backed generation job store & prompt deduplication queue.

Enables resilient Colab GPU worker execution with job tracking, latency telemetry,
cancellation, and prompt cache lookups across client reconnects.
"""

from __future__ import annotations

import hashlib
import sqlite3
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class GenerationJob:
    job_id: str
    prompt: str
    prompt_hash: str
    scene_id: str | None
    status: JobStatus
    progress: float
    phase: str
    error: str | None
    created_at: float
    updated_at: float
    duration_ms: float | None = None

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "prompt": self.prompt,
            "prompt_hash": self.prompt_hash,
            "scene_id": self.scene_id,
            "status": self.status.value,
            "progress": round(self.progress, 3),
            "phase": self.phase,
            "error": self.error,
            "created_at": round(self.created_at, 3),
            "updated_at": round(self.updated_at, 3),
            "duration_ms": round(self.duration_ms, 1) if self.duration_ms is not None else None,
        }


class GenerationJobStore:
    """Thread-safe SQLite store for 3D generation jobs & prompt cache deduplication."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generation_jobs (
                    job_id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    prompt_hash TEXT NOT NULL,
                    scene_id TEXT,
                    status TEXT NOT NULL,
                    progress REAL NOT NULL DEFAULT 0.0,
                    phase TEXT NOT NULL DEFAULT 'queued',
                    error TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    duration_ms REAL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_prompt_hash ON generation_jobs(prompt_hash, status)"
            )

    @staticmethod
    def hash_prompt(prompt: str, lighting: str | None = None) -> str:
        normalized = f"{prompt.strip().lower()}|{(lighting or '').lower()}"
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]

    def enqueue(self, prompt: str, lighting: str | None = None, scene_id: str | None = None) -> GenerationJob:
        now = time.time()
        job = GenerationJob(
            job_id=f"job_{uuid.uuid4().hex[:10]}",
            prompt=prompt.strip(),
            prompt_hash=self.hash_prompt(prompt, lighting),
            scene_id=scene_id,
            status=JobStatus.QUEUED,
            progress=0.0,
            phase="queued",
            error=None,
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO generation_jobs
                (job_id, prompt, prompt_hash, scene_id, status, progress, phase, error, created_at, updated_at, duration_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.job_id,
                    job.prompt,
                    job.prompt_hash,
                    job.scene_id,
                    job.status.value,
                    job.progress,
                    job.phase,
                    job.error,
                    job.created_at,
                    job.updated_at,
                    job.duration_ms,
                ),
            )
        return job

    def update_progress(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        progress: float | None = None,
        phase: str | None = None,
        scene_id: str | None = None,
        error: str | None = None,
    ) -> GenerationJob | None:
        current = self.get(job_id)
        if current is None:
            return None
        now = time.time()
        new_status = status or current.status
        new_progress = progress if progress is not None else current.progress
        new_phase = phase or current.phase
        new_scene_id = scene_id or current.scene_id
        new_error = error if error is not None else current.error
        duration_ms = current.duration_ms
        if new_status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
            duration_ms = (now - current.created_at) * 1000.0

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE generation_jobs
                SET status = ?, progress = ?, phase = ?, scene_id = ?, error = ?, updated_at = ?, duration_ms = ?
                WHERE job_id = ?
                """,
                (
                    new_status.value,
                    new_progress,
                    new_phase,
                    new_scene_id,
                    new_error,
                    now,
                    duration_ms,
                    job_id,
                ),
            )
        return self.get(job_id)

    def find_cached_scene(self, prompt: str, lighting: str | None = None) -> str | None:
        p_hash = self.hash_prompt(prompt, lighting)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT scene_id FROM generation_jobs
                WHERE prompt_hash = ? AND status = ? AND scene_id IS NOT NULL
                ORDER BY updated_at DESC LIMIT 1
                """,
                (p_hash, JobStatus.COMPLETED.value),
            ).fetchone()
            return str(row["scene_id"]) if row else None

    def get(self, job_id: str) -> GenerationJob | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM generation_jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
            return self._row_to_job(row) if row else None

    def list_recent(self, limit: int = 20) -> list[GenerationJob]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM generation_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_job(r) for r in rows]

    def summary_stats(self) -> dict:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) as cnt, AVG(duration_ms) as avg_ms FROM generation_jobs GROUP BY status"
            ).fetchall()
        counts = {r["status"]: int(r["cnt"]) for r in rows}
        completed_avg = next(
            (round(float(r["avg_ms"]), 1) for r in rows if r["status"] == JobStatus.COMPLETED.value and r["avg_ms"]),
            0.0,
        )
        return {
            "counts": counts,
            "total_jobs": sum(counts.values()),
            "avg_completed_ms": completed_avg,
        }

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> GenerationJob:
        return GenerationJob(
            job_id=row["job_id"],
            prompt=row["prompt"],
            prompt_hash=row["prompt_hash"],
            scene_id=row["scene_id"],
            status=JobStatus(row["status"]),
            progress=float(row["progress"]),
            phase=row["phase"],
            error=row["error"],
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
            duration_ms=float(row["duration_ms"]) if row["duration_ms"] is not None else None,
        )
