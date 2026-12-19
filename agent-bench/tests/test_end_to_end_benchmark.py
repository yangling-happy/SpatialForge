"""End-to-end reproducibility and report/CSV export tests on canonical v1.0.0 dataset."""

from __future__ import annotations

import json
from pathlib import Path

from spatialforge_bench.providers import create_provider
from spatialforge_bench.runner import export_comparison_bundle, export_report_artifacts, run_benchmark
from spatialforge_bench.schemas import BudgetPolicy

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_DATASET = REPO_ROOT / "docs" / "bench" / "datasets" / "v1.0.0"


def test_end_to_end_offline_reproducibility_and_honest_simulation_tags(tmp_path: Path) -> None:
    policy = BudgetPolicy(max_requests=400, max_concurrency=2)
    p1, b1 = create_provider("mock_oracle_noisy", policy, seed=20261219)
    p2, b2 = create_provider("mock_oracle_noisy", BudgetPolicy(max_requests=400, max_concurrency=1), seed=20261219)

    r1 = run_benchmark(CANONICAL_DATASET, p1, b1, run_seed=20261219, max_samples=25, max_episodes=3)
    r2 = run_benchmark(CANONICAL_DATASET, p2, b2, run_seed=20261219, max_samples=25, max_episodes=3)

    # Exact deterministic reproducibility across concurrency settings
    assert r1.is_simulated is True
    assert r1.result_badge == "SIMULATED OFFLINE BASELINE"
    assert r1.metrics.overall_accuracy == r2.metrics.overall_accuracy
    assert r1.metrics.grounding_mean_iou == r2.metrics.grounding_mean_iou
    assert r1.metrics.spl == r2.metrics.spl
    assert [s.score for s in r1.sample_results] == [s.score for s in r2.sample_results]

    # Compare against blind heuristic baseline
    p_blind, b_blind = create_provider("mock_center_bias", BudgetPolicy(max_requests=400), seed=20261219)
    r_blind = run_benchmark(CANONICAL_DATASET, p_blind, b_blind, run_seed=20261219, max_samples=25, max_episodes=3)
    assert r_blind.is_simulated is True

    art1 = export_report_artifacts(r1, tmp_path)
    art2 = export_report_artifacts(r_blind, tmp_path)
    for fp in (*art1.values(), *art2.values()):
        assert fp.exists() and fp.stat().st_size > 0

    bundle = export_comparison_bundle([art1["report_json"], art2["report_json"]], tmp_path)
    assert bundle["contains_simulated_runs"] is True
    assert bundle["contains_live_runs"] is False
    assert (tmp_path / "comparison.csv").exists()
    assert len(json.loads((tmp_path / "comparison.json").read_text())["runs"]) == 2
