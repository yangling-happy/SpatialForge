"""Shared Procedural PBR Texture & CJK Signage Factory.

Single source of truth for procedural PBR texture triplets (albedo, tangent-space normal,
glTF 2.0 metallic-roughness ORM) and crisp CJK storefront signage used across both
the self-serve blueprint onboarding pipeline and offline architectural baking scripts.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DEFAULT_SEED = 20261209

_FONT_CANDIDATES: tuple[str, ...] = (
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/HelveticaNeue.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)


def _rng(rng: np.random.Generator | None) -> np.random.Generator:
    return rng if rng is not None else np.random.default_rng(DEFAULT_SEED)


def load_cjk_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Resolve the crispest installed CJK font on macOS or Linux with safe fallback."""
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                idx = 2 if (bold and candidate.endswith("PingFang.ttc")) else 0
                return ImageFont.truetype(candidate, size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(candidate, size)
                except Exception:
                    continue
    return ImageFont.load_default()


def height_to_normal_map(height_f32: np.ndarray, strength: float = 2.6) -> Image.Image:
    """Convert normalized [0..1] 2D heightfield into a tangent-space RGB normal map."""
    h = np.asarray(height_f32, dtype=np.float32)
    dx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    dy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack(
        [nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5],
        axis=-1,
    )
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def make_orm_map(rough_f32: np.ndarray, metal_f32: float | np.ndarray = 0.04) -> Image.Image:
    """Encode glTF 2.0 metallicRoughnessTexture (R=255 AO, G=Roughness, B=Metallic)."""
    h, w = rough_f32.shape
    r = np.full((h, w), 255, dtype=np.uint8)
    g = np.clip(np.asarray(rough_f32, dtype=np.float32) * 255.0, 10, 252).astype(np.uint8)
    m_arr = np.broadcast_to(np.asarray(metal_f32, dtype=np.float32), (h, w))
    b = np.clip(m_arr * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")


def render_signage_texture(
    title: str,
    subtitle: str = "",
    *,
    bg: tuple[int, int, int] = (22, 118, 68),
    fg: tuple[int, int, int] = (250, 250, 248),
    accent: tuple[int, int, int] | None = None,
    size: tuple[int, int] = (768, 256),
    border_px: int = 8,
) -> Image.Image:
    """Render crisp storefront fascia signage with subtle vertical shading and auto-fit CJK text."""
    w, h = size
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    for y in range(h):
        shade = int(12 * (1.0 - y / max(h - 1, 1))) - 6
        c = tuple(max(0, min(255, ch + shade)) for ch in bg)
        draw.line([(0, y), (w, y)], fill=c)
    if accent:
        draw.rectangle([0, 0, w, 14], fill=accent)
        draw.rectangle([0, h - 14, w, h], fill=accent)
    draw.rectangle(
        [border_px, border_px, w - border_px - 1, h - border_px - 1],
        outline=accent or fg,
        width=4,
    )

    f_main_sz = int(h * (0.34 if subtitle else 0.44))
    f_main = load_cjk_font(f_main_sz, bold=True)
    while draw.textlength(title, font=f_main) > w * 0.84 and f_main_sz > 18:
        f_main_sz -= 3
        f_main = load_cjk_font(f_main_sz, bold=True)
    tw = draw.textlength(title, font=f_main)
    ty = int(h * 0.21) if subtitle else int((h - f_main_sz) * 0.46)
    draw.text(((w - tw) / 2, ty), title, fill=fg, font=f_main)

    if subtitle:
        f_sub_sz = int(h * 0.16)
        f_sub = load_cjk_font(f_sub_sz, bold=False)
        while draw.textlength(subtitle, font=f_sub) > w * 0.86 and f_sub_sz > 12:
            f_sub_sz -= 2
            f_sub = load_cjk_font(f_sub_sz, bold=False)
        sw = draw.textlength(subtitle, font=f_sub)
        draw.text(((w - sw) / 2, int(h * 0.64)), subtitle, fill=fg, font=f_sub)
    return im


def make_tile_wall_pbr(
    base_rgb: tuple[int, int, int],
    grout_rgb: tuple[int, int, int],
    tile_w: int = 48,
    tile_h: int = 24,
    size: int = 512,
    rough_tile: float = 0.32,
    rng: np.random.Generator | None = None,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Synthesize staggered ceramic facade tiles with recessed mortar normal & roughness maps."""
    gen = _rng(rng)
    arr = np.full((size, size, 3), base_rgb, dtype=np.int16)
    arr = np.clip(arr + gen.integers(-7, 8, size=(size, size, 1)), 0, 255).astype(np.uint8)
    height = np.full((size, size), 0.78, dtype=np.float32) + gen.uniform(
        -0.04, 0.04, (size, size)
    ).astype(np.float32)
    rough = np.full((size, size), rough_tile, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    r_im = Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8))
    r_draw = ImageDraw.Draw(r_im)

    for y in range(0, size, tile_h):
        draw.line([(0, y), (size, y)], fill=grout_rgb, width=3)
        h_draw.line([(0, y), (size, y)], fill=45, width=3)
        r_draw.line([(0, y), (size, y)], fill=232, width=3)
        shift = (tile_w // 2) if (y // tile_h) % 2 else 0
        for x in range(-shift, size, tile_w):
            draw.line([(x, y), (x, y + tile_h)], fill=grout_rgb, width=3)
            h_draw.line([(x, y), (x, y + tile_h)], fill=45, width=3)
            r_draw.line([(x, y), (x, y + tile_h)], fill=232, width=3)

    norm_im = height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=3.0)
    orm_im = make_orm_map(np.asarray(r_im, dtype=np.float32) / 255.0, metal_f32=0.04)
    return im, norm_im, orm_im


def make_grey_brick_pbr(
    size: int = 512, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Authentic staggered grey brick wall with lime-mortar normal & roughness relief."""
    gen = _rng(rng)
    arr = np.full((size, size, 3), [108, 112, 118], dtype=np.int16)
    height = np.full((size, size), 0.80, dtype=np.float32)
    rough = np.full((size, size), 0.78, dtype=np.float32)

    bh, bw = 24, 56
    for r_i, y in enumerate(range(0, size, bh)):
        shift = (bw // 2) if r_i % 2 else 0
        for x in range(-shift, size, bw):
            dv = int(gen.integers(-14, 15))
            y1, x0, x1 = min(size, y + bh), max(0, x), min(size, x + bw)
            if x1 > x0:
                arr[y:y1, x0:x1] = np.clip(np.array([108 + dv, 112 + dv, 118 + dv]), 45, 165)
                height[y:y1, x0:x1] = 0.78 + float(gen.uniform(-0.05, 0.05))
                rough[y:y1, x0:x1] = 0.76 + float(gen.uniform(-0.08, 0.08))

    arr = np.clip(arr + gen.integers(-5, 6, (size, size, 1)), 28, 195).astype(np.uint8)
    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    r_im = Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8))
    r_draw = ImageDraw.Draw(r_im)

    for r_i, y in enumerate(range(0, size, bh)):
        draw.line([(0, y), (size, y)], fill=(72, 75, 81), width=3)
        h_draw.line([(0, y), (size, y)], fill=35, width=3)
        r_draw.line([(0, y), (size, y)], fill=235, width=3)
        shift = (bw // 2) if r_i % 2 else 0
        for x in range(-shift, size, bw):
            draw.line([(x, y), (x, y + bh)], fill=(72, 75, 81), width=3)
            h_draw.line([(x, y), (x, y + bh)], fill=35, width=3)
            r_draw.line([(x, y), (x, y + bh)], fill=235, width=3)

    norm_im = height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=3.4)
    orm_im = make_orm_map(np.asarray(r_im, dtype=np.float32) / 255.0, metal_f32=0.03)
    return im, norm_im, orm_im


def make_grey_roof_tile_pbr(
    size: int = 512, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Corrugated traditional Chinese grey barrel roof tiles with normal depth."""
    gen = _rng(rng)
    xs = np.linspace(0, 14 * 2 * math.pi, size, dtype=np.float32)
    wave = 0.5 + 0.5 * np.cos(xs)[None, :]
    ys = np.linspace(0, 10, size, dtype=np.float32)
    lap = ((ys % 1.0) * 0.25)[:, None]
    height = np.clip(0.35 + 0.55 * wave - lap, 0.05, 1.0)

    base = 56.0 + 36.0 * height
    arr = np.stack([base * 0.96, base * 0.99, base * 1.06], axis=-1)
    arr = np.clip(arr + gen.integers(-5, 6, (size, size, 1)), 24, 150).astype(np.uint8)
    rough = np.clip(
        0.68 - 0.14 * wave + gen.uniform(-0.04, 0.04, (size, size)), 0.38, 0.88
    ).astype(np.float32)

    return (
        Image.fromarray(arr, mode="RGB"),
        height_to_normal_map(height, strength=4.2),
        make_orm_map(rough, metal_f32=0.06),
    )


def make_wood_pbr(
    base_rgb: tuple[int, int, int] = (74, 46, 30),
    rough_base: float = 0.44,
    size: int = 512,
    rng: np.random.Generator | None = None,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Procedural timber grain albedo, normal, and roughness maps."""
    gen = _rng(rng)
    x = np.linspace(0, 26, size, dtype=np.float32)[None, :]
    y = np.linspace(0, 5, size, dtype=np.float32)[:, None]
    grain = np.sin(x * 1.8 + np.sin(y * 1.4) * 1.6) * 0.5 + np.sin(x * 4.5) * 0.25
    height = np.clip(0.55 + 0.28 * grain + gen.uniform(-0.04, 0.04, (size, size)), 0.1, 0.98).astype(
        np.float32
    )
    rgb = np.array(base_rgb, dtype=np.float32)[None, None, :] * (
        0.84 + 0.24 * (height[:, :, None] - 0.5)
    )
    arr = np.clip(rgb, 8, 245).astype(np.uint8)
    rough = np.clip(rough_base + 0.12 * (0.5 - grain), 0.22, 0.85).astype(np.float32)
    return Image.fromarray(arr, mode="RGB"), height_to_normal_map(height, strength=2.2), make_orm_map(rough, 0.05)


def make_stainless_pbr(
    size: int = 512, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Brushed 304 stainless steel PBR triplet for open-kitchen hoods and benches."""
    gen = _rng(rng)
    rows = gen.uniform(-1.0, 1.0, (size, 1)).astype(np.float32)
    streaks = np.repeat(rows, size, axis=1) * 0.5 + gen.uniform(-0.2, 0.2, (size, size)).astype(
        np.float32
    )
    height = np.clip(0.5 + 0.18 * streaks, 0.1, 0.9)
    base = 186.0 + streaks * 14.0
    arr = np.clip(np.stack([base * 0.98, base, base * 1.03], axis=-1), 130, 232).astype(np.uint8)
    rough = np.clip(0.24 + 0.08 * np.abs(streaks), 0.14, 0.42).astype(np.float32)
    return Image.fromarray(arr, mode="RGB"), height_to_normal_map(height, strength=1.4), make_orm_map(rough, 0.88)


def make_firelane_asphalt_pbr(
    size: int = 768, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Urban-village asphalt pavement with yellow no-parking fire-lane markings."""
    gen = _rng(rng)
    s = size / 768.0
    noise_g = gen.uniform(0.0, 1.0, (size, size)).astype(np.float32)
    arr = np.full((size, size, 3), [50, 53, 58], dtype=np.int16) + (
        (noise_g[:, :, None] - 0.5) * 20
    ).astype(np.int16)
    arr = np.clip(arr, 26, 94).astype(np.uint8)
    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    curb_y0 = int(round(92 * s))
    curb_y1 = max(curb_y0 + 2, int(round(106 * s)))
    draw.rectangle([0, 0, size, max(2, int(round(96 * s)))], fill=(116, 118, 114))
    draw.rectangle([0, curb_y0, size, curb_y1], fill=(168, 168, 162))
    gx0 = int(round(96 * s))
    gy0 = int(round(200 * s))
    gx1 = max(gx0 + 4, size - gx0)
    gy1 = max(gy0 + 4, size - int(round(150 * s)))
    yellow = (226, 186, 54)
    line_w = max(2, int(round(10 * s)))
    diag_w = max(2, int(round(7 * s)))
    draw.rectangle([gx0, gy0, gx1, gy1], outline=yellow, width=line_w)
    step = max(8, int(round(64 * s)))
    for x in range(gx0 - (gy1 - gy0), gx1 + step, step):
        draw.line([(x, gy0), (x + (gy1 - gy0), gy1)], fill=yellow, width=diag_w)
        draw.line([(x + (gy1 - gy0), gy0), (x, gy1)], fill=yellow, width=diag_w)
    draw.rectangle([0, curb_y1, max(0, gx0 - 1), size], fill=(52, 55, 60))
    draw.rectangle([min(size, gx1 + 1), curb_y1, size, size], fill=(52, 55, 60))
    draw.rectangle([0, min(size, gy1 + 1), size, size], fill=(52, 55, 60))
    draw.rectangle([gx0, gy0, gx1, gy1], outline=yellow, width=line_w)
    f_lbl = load_cjk_font(max(10, int(round(40 * s))), bold=True)
    lbl = "消防通道 禁止占用"
    lw = draw.textlength(lbl, font=f_lbl)
    bx0 = max(0.0, (size - lw) / 2 - 18 * s)
    by0 = max(0.0, gy0 - 62 * s)
    bx1 = min(float(size), (size + lw) / 2 + 18 * s)
    by1 = max(by0 + 2, gy0 - 10 * s)
    draw.rectangle([bx0, by0, bx1, by1], fill=(46, 48, 54))
    draw.text(((size - lw) / 2, max(0.0, gy0 - 58 * s)), lbl, fill=yellow, font=f_lbl)

    height = noise_g * 0.45 + 0.35
    height[curb_y0:curb_y1, :] = 0.85
    rough = np.full((size, size), 0.84, dtype=np.float32)
    rough[curb_y0:curb_y1, :] = 0.62
    return im, height_to_normal_map(height, strength=2.2), make_orm_map(rough, 0.04)


def make_terrazzo_tactile_pbr(
    size: int = 768, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Underground metro plaza terrazzo flooring with central tactile guidance paving."""
    gen = _rng(rng)
    arr = np.full((size, size, 3), [208, 206, 200], dtype=np.int16)
    arr = np.clip(arr + gen.integers(-8, 9, (size, size, 1)), 170, 232).astype(np.uint8)
    height = np.full((size, size), 0.60, dtype=np.float32)
    rough = np.full((size, size), 0.28, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    for p in range(0, size, 96):
        draw.line([(p, 0), (p, size)], fill=(170, 168, 162), width=2)
        draw.line([(0, p), (size, p)], fill=(170, 168, 162), width=2)
        h_draw.line([(p, 0), (p, size)], fill=90, width=2)
        h_draw.line([(0, p), (size, p)], fill=90, width=2)
    tx = size // 2 - 28
    draw.rectangle([tx, 0, tx + 56, size], fill=(220, 178, 48))
    for rx in range(tx + 8, tx + 52, 12):
        draw.line([(rx, 0), (rx, size)], fill=(185, 146, 32), width=3)
        h_draw.line([(rx, 0), (rx, size)], fill=235, width=4)
    rough[:, tx : tx + 56] = 0.56
    return im, height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=2.6), make_orm_map(rough, 0.06)


def make_snow_cobble_pbr(
    size: int = 768, rng: np.random.Generator | None = None
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Snow-dusted Beijing bluestone alley paving with wet reflective center slabs."""
    gen = _rng(rng)
    arr = np.full((size, size, 3), [66, 72, 82], dtype=np.int16)
    arr = np.clip(arr + gen.integers(-10, 11, (size, size, 1)), 40, 104).astype(np.uint8)
    height = np.full((size, size), 0.68, dtype=np.float32)
    rough = np.full((size, size), 0.30, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    for y in range(0, size, 48):
        offset = 32 if (y // 48) % 2 else 0
        draw.line([(0, y), (size, y)], fill=(42, 46, 54), width=3)
        h_draw.line([(0, y), (size, y)], fill=64, width=3)
        for x in range(-offset, size, 88):
            draw.line([(x, y), (x, y + 48)], fill=(42, 46, 54), width=3)
            h_draw.line([(x, y), (x, y + 48)], fill=64, width=3)
    s = size / 768.0
    band_h = max(8, int(round(112 * s)))
    for band in [(0, 0, size, band_h), (0, size - band_h, size, size)]:
        draw.rectangle(band, fill=(230, 235, 242))
        h_draw.rectangle(band, fill=225)
    y_lo = max(4, int(round(90 * s)))
    y_hi = max(y_lo + 2, int(round(160 * s)))
    for _ in range(180):
        sx = int(gen.integers(0, size))
        sy = int(gen.integers(y_lo, y_hi)) if gen.random() > 0.5 else int(gen.integers(size - y_hi, size - y_lo))
        r = max(2, int(gen.integers(max(2, int(round(6 * s))), max(4, int(round(22 * s))))))
        draw.ellipse([sx - r, sy - r // 2, sx + r, sy + r // 2], fill=(224, 230, 238))
        h_draw.ellipse([sx - r, sy - r // 2, sx + r, sy + r // 2], fill=215)

    snow_r = max(8, int(round(135 * s)))
    rough[:snow_r, :] = 0.88
    rough[size - snow_r :, :] = 0.88
    return im, height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=2.8), make_orm_map(rough, 0.05)
