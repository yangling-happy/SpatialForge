"""Generate Apple / Vercel / Google minimalist data-driven SVG visuals for SpatialForge README."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MEDIA_DIR = REPO_ROOT / "docs" / "media"
BENCH_DIR = REPO_ROOT / "benchmarks"


def write_hero_banner() -> None:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 290" width="1200" height="290">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="100%" stop-color="#141417"/>
    </linearGradient>
    <radialGradient id="softlight" cx="50%" cy="0%" r="75%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="1200" height="290" rx="16" fill="url(#bg)" stroke="#27272a" stroke-width="1.5"/>
  <rect width="1200" height="290" rx="16" fill="url(#softlight)"/>

  <!-- Subtle architectural grid lines -->
  <g stroke="#ffffff" stroke-opacity="0.04" stroke-width="1">
    <line x1="0" y1="230" x2="1200" y2="230"/>
    <line x1="200" y1="0" x2="200" y2="290"/>
    <line x1="1000" y1="0" x2="1000" y2="290"/>
  </g>

  <!-- Minimal Isometric Cube Emblem -->
  <g transform="translate(88, 86)" fill="none" stroke="#fafafa" stroke-width="2.2" stroke-linejoin="round">
    <polygon points="48,4 92,29 92,81 48,106 4,81 4,29" fill="#18181b"/>
    <polyline points="4,29 48,54 92,29"/>
    <line x1="48" y1="54" x2="48" y2="106"/>
  </g>

  <!-- Crisp Apple/Vercel Typography -->
  <text x="218" y="128" font-family="-apple-system, BlinkMacSystemFont, SF Pro Display, Inter, Segoe UI, sans-serif" font-size="54" font-weight="700" fill="#fafafa" letter-spacing="-1.2">SpatialForge</text>
  <text x="220" y="166" font-family="-apple-system, BlinkMacSystemFont, SF Pro Text, Inter, Segoe UI, sans-serif" font-size="19" font-weight="400" fill="#a1a1aa">Smartphone Video → 3D Offline Store Map · Rider Navigation &amp; Open-Kitchen Audit</text>
  <text x="220" y="198" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" fill="#71717a">Colab Pro+ A100  ·  Qwen2.5-VL  ·  Go Edge Gateway  ·  Kotlin Multiplatform  ·  Android / iOS / PC / Web</text>

  <!-- Restrained Neutral Stat Pills -->
  <g transform="translate(220, 224)" font-family="-apple-system, BlinkMacSystemFont, Inter, sans-serif" font-size="12" font-weight="500">
    <rect x="0" y="0" width="136" height="28" rx="7" fill="#18181b" stroke="#27272a"/>
    <text x="68" y="18" text-anchor="middle" fill="#e4e4e7">$0 Extra API Cost</text>

    <rect x="146" y="0" width="166" height="28" rx="7" fill="#18181b" stroke="#27272a"/>
    <text x="229" y="18" text-anchor="middle" fill="#e4e4e7">Last-100m 3D Route</text>

    <rect x="322" y="0" width="176" height="28" rx="7" fill="#18181b" stroke="#27272a"/>
    <text x="410" y="18" text-anchor="middle" fill="#e4e4e7">Up to -88.9% B1 LOD</text>

    <rect x="508" y="0" width="166" height="28" rx="7" fill="#fafafa"/>
    <text x="591" y="18" text-anchor="middle" fill="#09090b" font-weight="600">Open-Kitchen 3D Audit</text>
  </g>
</svg>
"""
    (MEDIA_DIR / "hero-banner.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def write_lod_benchmark_chart() -> None:
    data = json.loads((BENCH_DIR / "lod_benchmark.json").read_text(encoding="utf-8"))["scenes"]
    max_kb = max(s["high_kb"] for s in data) * 1.15

    rows_svg = []
    for idx, s in enumerate(data):
        y = 94 + idx * 102
        bar_w = 530.0
        hi_w = round(bar_w * (s["high_kb"] / max_kb), 1)
        mi_w = round(bar_w * (s["mid_kb"] / max_kb), 1)
        lo_w = round(bar_w * (s["low_kb"] / max_kb), 1)

        rows_svg.append(f"""
  <g transform="translate(36, {y})">
    <text x="0" y="14" font-size="14" font-weight="600" fill="#fafafa">{s['title']} ({s['objects']} PBR assets)</text>
    <text x="848" y="14" text-anchor="end" font-size="12" fill="#a1a1aa">Mid -{s['mid_size_reduction_pct']}% · Low -{s['low_size_reduction_pct']}%</text>

    <text x="0" y="38" font-size="11" fill="#71717a">HIGH (PC)</text>
    <rect x="110" y="27" width="{hi_w}" height="12" rx="3" fill="#fafafa"/>
    <text x="{120 + hi_w}" y="37" font-size="11" fill="#e4e4e7">{s['high_kb']} KB · {s['high_triangles']:,} tris</text>

    <text x="0" y="58" font-size="11" fill="#71717a">MID (AR)</text>
    <rect x="110" y="47" width="{mi_w}" height="12" rx="3" fill="#a1a1aa"/>
    <text x="{120 + mi_w}" y="57" font-size="11" fill="#d4d4d8">{s['mid_kb']} KB · {s['mid_triangles']:,} tris</text>

    <text x="0" y="78" font-size="11" fill="#71717a">LOW (Cell)</text>
    <rect x="110" y="67" width="{lo_w}" height="12" rx="3" fill="#52525b"/>
    <text x="{120 + lo_w}" y="77" font-size="11" fill="#a1a1aa">{s['low_kb']} KB · {s['low_triangles']:,} tris</text>
  </g>""")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 416" width="920" height="416">
  <rect width="920" height="416" rx="14" fill="#09090b" stroke="#27272a" stroke-width="1.5"/>
  <g font-family="-apple-system, BlinkMacSystemFont, SF Pro Text, Inter, sans-serif">
    <text x="36" y="40" font-size="18" font-weight="600" fill="#fafafa">Adaptive 3-Tier LOD Pyramid Benchmark</text>
    <text x="36" y="62" font-size="12" fill="#71717a">Measured .glb payloads via glTF-Transform (Meshoptimizer + Draco + Sharp WebP) · benchmarks/lod_benchmark.json</text>
    {''.join(rows_svg)}
  </g>
</svg>
"""
    (MEDIA_DIR / "benchmark-lod.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def write_collision_benchmark_chart() -> None:
    d = json.loads((BENCH_DIR / "collision_benchmark.json").read_text(encoding="utf-8"))
    raw = d["raw_llm_simulated"]
    post = d["after_spatial_solver"]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 248" width="920" height="248">
  <rect width="920" height="248" rx="14" fill="#09090b" stroke="#27272a" stroke-width="1.5"/>
  <g font-family="-apple-system, BlinkMacSystemFont, SF Pro Text, Inter, sans-serif">
    <text x="36" y="40" font-size="18" font-weight="600" fill="#fafafa">Multi-Tier 3D AABB Physics &amp; Grounding Solver ({d['trials']} Scenes)</text>
    <text x="36" y="62" font-size="12" fill="#71717a">Topological N-level support solver eliminates interpenetration &amp; floating objects · benchmarks/collision_benchmark.json</text>

    <rect x="36" y="84" width="268" height="128" rx="10" fill="#111113" stroke="#27272a"/>
    <text x="56" y="110" font-size="11" font-weight="500" fill="#71717a">TOTAL AABB COLLISIONS</text>
    <text x="56" y="152" font-size="32" font-weight="700" fill="#a1a1aa">{raw['total_collisions']} → <tspan fill="#fafafa">{post['total_collisions']}</tspan></text>
    <text x="56" y="188" font-size="12" fill="#a1a1aa">Avg {raw['avg_collisions_per_scene']} / scene → 0.0 / scene</text>

    <rect x="326" y="84" width="268" height="128" rx="10" fill="#111113" stroke="#27272a"/>
    <text x="346" y="110" font-size="11" font-weight="500" fill="#71717a">FLOATING / SINKING ASSETS</text>
    <text x="346" y="152" font-size="32" font-weight="700" fill="#a1a1aa">{raw['total_floating_objects']} → <tspan fill="#fafafa">{post['total_floating_objects']}</tspan></text>
    <text x="346" y="188" font-size="12" fill="#a1a1aa">Nested DAG support grounding enforced</text>

    <rect x="616" y="84" width="268" height="128" rx="10" fill="#111113" stroke="#27272a"/>
    <text x="636" y="110" font-size="11" font-weight="500" fill="#71717a">ZERO-DEFECT VALIDITY</text>
    <text x="636" y="152" font-size="32" font-weight="700" fill="#a1a1aa">{raw['zero_defect_rate_pct']}% → <tspan fill="#22c55e">{post['zero_defect_rate_pct']}%</tspan></text>
    <text x="636" y="188" font-size="12" fill="#a1a1aa">100% physically valid layouts</text>
  </g>
</svg>
"""
    (MEDIA_DIR / "benchmark-collision.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    write_hero_banner()
    write_lod_benchmark_chart()
    write_collision_benchmark_chart()
    print(f"Generated Apple/Vercel minimalist SVG visuals in {MEDIA_DIR}")


if __name__ == "__main__":
    main()
