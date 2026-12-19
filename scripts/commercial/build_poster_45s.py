#!/usr/bin/env python3
"""Generate a clean 16:9 Apple/OpenAI-style clickable video poster (zero middots, calm minimalism)."""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_poster(
    mp4_path: Path,
    out_path: Path,
    timestamp: float = 7.05,
    hero_png: Path | None = None,
) -> None:
    w, h, ss = 1280, 720, 2

    if hero_png is not None and hero_png.exists():
        base = Image.open(hero_png).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    else:
        with tempfile.TemporaryDirectory(prefix="sf_poster_") as tmp:
            raw_frame = Path(tmp) / "hero.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{timestamp:.2f}",
                    "-i",
                    str(mp4_path),
                    "-frames:v",
                    "1",
                    str(raw_frame),
                ],
                check=True,
            )
            base = Image.open(raw_frame).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)

    # Clean bottom legibility scrim to replace film caption with minimal poster lockup
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(h):
        t_bot = max(0.0, (y - h * 0.62) / (h * 0.38))
        t_top = max(0.0, (h * 0.16 - y) / (h * 0.16))
        alpha = max(int((t_bot**1.35) * 235), int((t_top**1.8) * 50))
        if alpha > 0:
            od.line([(0, y), (w, y)], fill=(8, 10, 14, alpha))
    img = Image.alpha_composite(base, overlay)

    # Centered frosted-glass circular Play button
    cx, cy, r = w // 2, h // 2 - 8, 52
    blur_crop = img.crop((cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8)).filter(
        ImageFilter.GaussianBlur(14)
    )
    mask_hr = Image.new("L", ((r * 2 + 16) * ss, (r * 2 + 16) * ss), 0)
    ImageDraw.Draw(mask_hr).ellipse([8 * ss, 8 * ss, (r * 2 + 8) * ss, (r * 2 + 8) * ss], fill=255)
    mask = mask_hr.resize((r * 2 + 16, r * 2 + 16), Image.Resampling.LANCZOS)
    img.paste(blur_crop, (cx - r - 8, cy - r - 8), mask)

    hi = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hi)
    hd.ellipse(
        [(cx - r - 2) * ss, (cy - r - 2) * ss, (cx + r + 2) * ss, (cy + r + 2) * ss],
        fill=(10, 12, 18, 130),
        outline=(255, 255, 255, 200),
        width=3,
    )
    hd.polygon(
        [
            ((cx - 14) * ss, (cy - 21) * ss),
            ((cx - 14) * ss, (cy + 21) * ss),
            ((cx + 24) * ss, cy * ss),
        ],
        fill=(255, 255, 255, 250),
    )

    font_title = load_font(
        [
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
        ],
        32 * ss,
    )
    font_sub = load_font(
        [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/System/Library/Fonts/SFNS.ttf",
        ],
        18 * ss,
    )
    font_pill = load_font(
        ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"],
        16 * ss,
    )

    hd.text((48 * ss, (h - 92) * ss), "SpatialForge", font=font_title, fill=(245, 245, 247, 252))
    hd.text(
        (48 * ss, (h - 48) * ss),
        "把手机实拍变成立体门店地图",
        font=font_sub,
        fill=(220, 224, 232, 215),
    )

    pill_text = "0:45"
    tb = hd.textbbox((0, 0), pill_text, font=font_pill)
    pw = (tb[2] - tb[0]) + 34 * ss
    ph = 36 * ss
    px2, py2 = (w - 44) * ss, (h - 38) * ss
    px1, py1 = px2 - pw, py2 - ph
    hd.rounded_rectangle(
        [px1, py1, px2, py2],
        radius=18 * ss,
        fill=(12, 14, 20, 200),
        outline=(255, 255, 255, 85),
        width=2,
    )
    hd.text((px1 + 17 * ss, py1 + 8 * ss), pill_text, font=font_pill, fill=(245, 245, 247, 245))

    hi_down = hi.resize((w, h), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, hi_down).convert("RGB").save(out_path, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 16:9 launch film poster thumbnail")
    parser.add_argument("--video", type=Path, required=True, help="Input 45s MP4 path")
    parser.add_argument("--out", type=Path, required=True, help="Output PNG poster path")
    parser.add_argument("--ts", type=float, default=7.05, help="Hero frame timestamp (s)")
    parser.add_argument("--hero-png", type=Path, default=None, help="Optional clean zero-overlay hero PNG")
    args = parser.parse_args()
    build_poster(args.video, args.out, args.ts, args.hero_png)
    print(f"Built launch film poster -> {args.out}")


if __name__ == "__main__":
    main()
