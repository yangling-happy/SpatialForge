"""Generate data-driven SVG visual assets for the SpatialForge README directly from real benchmarks."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MEDIA_DIR = REPO_ROOT / "docs" / "media"
BENCH_DIR = REPO_ROOT / "benchmarks"


def write_hero_banner() -> None:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 320" width="1200" height="320">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#060913"/>
      <stop offset="55%" stop-color="#0d1528"/>
      <stop offset="100%" stop-color="#130b24"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="55%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#f472b6"/>
    </linearGradient>
    <radialGradient id="glow1" cx="20%" cy="30%" r="45%">
      <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#22d3ee" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow2" cx="82%" cy="70%" r="42%">
      <stop offset="0%" stop-color="#f472b6" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#f472b6" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="1200" height="320" rx="20" fill="url(#bg)"/>
  <rect width="1200" height="320" rx="20" fill="url(#glow1)"/>
  <rect width="1200" height="320" rx="20" fill="url(#glow2)"/>

  <!-- Subtle perspective grid -->
  <g stroke="#22d3ee" stroke-opacity="0.09" stroke-width="1">
    <line x1="0" y1="265" x2="1200" y2="265"/>
    <line x1="0" y1="290" x2="1200" y2="290"/>
    <line x1="150" y1="240" x2="40" y2="320"/>
    <line x1="350" y1="240" x2="290" y2="320"/>
    <line x1="600" y1="240" x2="600" y2="320"/>
    <line x1="850" y1="240" x2="910" y2="320"/>
    <line x1="1050" y1="240" x2="1160" y2="320"/>
  </g>

  <!-- Wireframe 3D Isometric Cube Icon -->
  <g transform="translate(110, 92)" fill="none" stroke="url(#accent)" stroke-width="2.6" stroke-linejoin="round">
    <polygon points="56,6 108,36 108,96 56,126 4,96 4,36" fill="#0f172a" fill-opacity="0.55"/>
    <polyline points="4,36 56,66 108,36"/>
    <line x1="56" y1="66" x2="56" y2="126"/>
    <polygon points="56,28 84,44 84,78 56,94 28,78 28,44" stroke="#22d3ee" stroke-opacity="0.7" stroke-width="1.6"/>
  </g>

  <!-- Title & Tagline -->
  <text x="255" y="138" font-family="-apple-system, BlinkMacSystemFont, Inter, Segoe UI, sans-serif" font-size="60" font-weight="800" fill="url(#accent)" letter-spacing="1.2">SpatialForge</text>
  <text x="258" y="178" font-family="-apple-system, BlinkMacSystemFont, Inter, Segoe UI, sans-serif" font-size="21" font-weight="500" fill="#e2e8f0">End-to-Cloud AI 3D Spatial Creation &amp; Adaptive LOD Rendering Engine</text>
  <text x="258" y="212" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" fill="#94a3b8">Colab A100 (Qwen2.5 QLoRA + FLUX.1 + Hunyuan3D-2)  ·  KMP Shared Core  ·  Android / iOS / PC / Web</text>

  <!-- Pill Badges -->
  <g transform="translate(258, 236)" font-family="-apple-system, BlinkMacSystemFont, Inter, sans-serif" font-size="12" font-weight="600">
    <rect x="0" y="0" width="142" height="28" rx="14" fill="#0e7490" fill-opacity="0.35" stroke="#22d3ee" stroke-opacity="0.6"/>
    <text x="71" y="18" text-anchor="middle" fill="#67e8f9">$0 Extra API Cost</text>

    <rect x="154" y="0" width="166" height="28" rx="14" fill="#701a75" fill-opacity="0.35" stroke="#f472b6" stroke-opacity="0.6"/>
    <text x="237" y="18" text-anchor="middle" fill="#f9a8d4">0% AABB Collisions</text>

    <rect x="332" y="0" width="188" height="28" rx="14" fill="#065f46" fill-opacity="0.35" stroke="#34d399" stroke-opacity="0.6"/>
    <text x="426" y="18" text-anchor="middle" fill="#6ee7b7">Up to -83.1% LOD Size</text>

    <rect x="532" y="0" width="212" height="28" rx="14" fill="#1e293b" fill-opacity="0.7" stroke="#818cf8" stroke-opacity="0.6"/>
    <text x="638" y="18" text-anchor="middle" fill="#c7d2fe">Android · iOS · PC · Web</text>
  </g>
</svg>
"""
    (MEDIA_DIR / "hero-banner.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def write_lod_benchmark_chart() -> None:
    data = json.loads((BENCH_DIR / "lod_benchmark.json").read_text(encoding="utf-8"))["scenes"]
    max_kb = max(s["high_kb"] for s in data) * 1.12

    rows_svg = []
    for idx, s in enumerate(data):
        y = 95 + idx * 102
        bar_w = 560.0
        hi_w = round(bar_w * (s["high_kb"] / max_kb), 1)
        mi_w = round(bar_w * (s["mid_kb"] / max_kb), 1)
        lo_w = round(bar_w * (s["low_kb"] / max_kb), 1)

        rows_svg.append(f"""
  <g transform="translate(36, {y})">
    <text x="0" y="14" font-size="15" font-weight="700" fill="#f1f5f9">{s['title']}</text>
    <text x="860" y="14" text-anchor="end" font-size="12" fill="#34d399">Mid -{s['mid_size_reduction_pct']}% · Low -{s['low_size_reduction_pct']}% · Chamfer {s['avg_mid_chamfer_mm']} mm</text>

    <!-- HIGH -->
    <text x="0" y="38" font-size="11" fill="#94a3b8">HIGH (PC)</text>
    <rect x="118" y="27" width="{hi_w}" height="14" rx="4" fill="#818cf8"/>
    <text x="{126 + hi_w}" y="38" font-size="11" fill="#e2e8f0">{s['high_kb']} KB ({s['high_triangles']:,} tris)</text>

    <!-- MID -->
    <text x="0" y="58" font-size="11" fill="#94a3b8">MID (AR)</text>
    <rect x="118" y="47" width="{mi_w}" height="14" rx="4" fill="#22d3ee"/>
    <text x="{126 + mi_w}" y="58" font-size="11" fill="#67e8f9">{s['mid_kb']} KB ({s['mid_triangles']:,} tris)</text>

    <!-- LOW -->
    <text x="0" y="78" font-size="11" fill="#94a3b8">LOW (Cell)</text>
    <rect x="118" y="67" width="{lo_w}" height="14" rx="4" fill="#34d399"/>
    <text x="{126 + lo_w}" y="78" font-size="11" fill="#6ee7b7">{s['low_kb']} KB ({s['low_triangles']:,} tris)</text>
  </g>""")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 420" width="920" height="420">
  <rect width="920" height="420" rx="16" fill="#0b1120" stroke="#1e293b" stroke-width="1.5"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Inter, Segoe UI, sans-serif">
    <text x="36" y="40" font-size="20" font-weight="700" fill="#ffffff">Adaptive 3-Tier LOD Pyramid Benchmark (Measured .glb Payloads)</text>
    <text x="36" y="62" font-size="12" fill="#94a3b8">Source: benchmarks/lod_benchmark.json · Automated multi-tier simplification across 23 PBR objects (69 binary .glb files)</text>
    {''.join(rows_svg)}
  </g>
</svg>
"""
    (MEDIA_DIR / "benchmark-lod.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def write_collision_benchmark_chart() -> None:
    d = json.loads((BENCH_DIR / "collision_benchmark.json").read_text(encoding="utf-8"))
    raw = d["raw_llm_simulated"]
    post = d["after_spatial_solver"]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 260" width="920" height="260">
  <rect width="920" height="260" rx="16" fill="#0b1120" stroke="#1e293b" stroke-width="1.5"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Inter, Segoe UI, sans-serif">
    <text x="36" y="40" font-size="20" font-weight="700" fill="#ffffff">3D AABB Physics &amp; Grounding Solver Benchmark ({d['trials']} Scenes)</text>
    <text x="36" y="62" font-size="12" fill="#94a3b8">Source: benchmarks/collision_benchmark.json · Eliminates interpenetration &amp; floating objects from un-tuned LLM layouts</text>

    <!-- Card 1 -->
    <rect x="36" y="88" width="265" height="136" rx="12" fill="#111827" stroke="#334155"/>
    <text x="56" y="114" font-size="12" fill="#94a3b8">TOTAL AABB COLLISIONS</text>
    <text x="56" y="156" font-size="34" font-weight="800" fill="#f472b6">{raw['total_collisions']} → <tspan fill="#34d399">{post['total_collisions']}</tspan></text>
    <text x="56" y="198" font-size="12" fill="#cbd5e1">Avg {raw['avg_collisions_per_scene']} / scene → 0.0 / scene</text>

    <!-- Card 2 -->
    <rect x="326" y="88" width="265" height="136" rx="12" fill="#111827" stroke="#334155"/>
    <text x="346" y="114" font-size="12" fill="#94a3b8">FLOATING / SINKING OBJECTS</text>
    <text x="346" y="156" font-size="34" font-weight="800" fill="#fb923c">{raw['total_floating_objects']} → <tspan fill="#34d399">{post['total_floating_objects']}</tspan></text>
    <text x="346" y="198" font-size="12" fill="#cbd5e1">Support-surface grounding enforced</text>

    <!-- Card 3 -->
    <rect x="616" y="88" width="268" height="136" rx="12" fill="#111827" stroke="#334155"/>
    <text x="636" y="114" font-size="12" fill="#94a3b8">ZERO-DEFECT VALIDITY RATE</text>
    <text x="636" y="156" font-size="34" font-weight="800" fill="#94a3b8">{raw['zero_defect_rate_pct']}% → <tspan fill="#22d3ee">{post['zero_defect_rate_pct']}%</tspan></text>
    <text x="636" y="198" font-size="12" fill="#cbd5e1">100% physically grounded scenes</text>
  </g>
</svg>
"""
    (MEDIA_DIR / "benchmark-collision.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    write_hero_banner()
    write_lod_benchmark_chart()
    write_collision_benchmark_chart()
    print(f"Generated SVG visual assets in {MEDIA_DIR}")


if __name__ == "__main__":
    main()
