"""Build product-perspective user-flow GIF and edited Apple-minimalist H.264 MP4 demo reel."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
MEDIA_DIR = REPO_ROOT / "docs" / "media"

WIDTH = 1280
HEIGHT = 800
FPS = 30


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _make_card(title: str, subtitle: str, footer: str) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), (9, 9, 11))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([44, 44, WIDTH - 44, HEIGHT - 44], radius=18, outline=(39, 39, 42), width=2)

    f_title = _load_font(56, bold=True)
    f_sub = _load_font(22, bold=False)
    f_foot = _load_font(15, bold=False)

    tb = draw.textbbox((0, 0), title, font=f_title)
    tw = tb[2] - tb[0]
    draw.text(((WIDTH - tw) // 2, HEIGHT // 2 - 72), title, fill=(250, 250, 250), font=f_title)

    sb = draw.textbbox((0, 0), subtitle, font=f_sub)
    sw = sb[2] - sb[0]
    draw.text(((WIDTH - sw) // 2, HEIGHT // 2 + 12), subtitle, fill=(161, 161, 170), font=f_sub)

    fb = draw.textbbox((0, 0), footer, font=f_foot)
    fw = fb[2] - fb[0]
    draw.text(((WIDTH - fw) // 2, HEIGHT - 108), footer, fill=(113, 113, 122), font=f_foot)
    return img


def _overlay_step_pill(img: Image.Image, step_tag: str, caption: str, bottom: bool = False) -> Image.Image:
    out = img.copy().convert("RGBA")
    overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    f_ch = _load_font(12, bold=True)
    f_cap = _load_font(12, bold=False)

    combined = f"{step_tag}  |  {caption}"
    tb = draw.textbbox((0, 0), combined, font=f_cap)
    tw = tb[2] - tb[0]
    box_w = min(650, tw + 34)
    x0 = (WIDTH - box_w) // 2
    y0 = HEIGHT - 122 if bottom else 80

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + 32],
        radius=16,
        fill=(9, 9, 11, 228),
        outline=(255, 255, 255, 48),
        width=1,
    )
    draw.text((x0 + 17, y0 + 9), step_tag, fill=(250, 250, 250, 255), font=f_ch)
    cb = draw.textbbox((0, 0), step_tag + "  |  ", font=f_ch)
    draw.text((x0 + 17 + (cb[2] - cb[0]), y0 + 9), caption, fill=(212, 212, 216, 255), font=f_cap)

    return Image.alpha_composite(out, overlay).convert("RGB")


def _render_clip_with_motion(
    image_path: Path,
    out_mp4: Path,
    duration_sec: float,
    zoom_rate: float = 0.0007,
    pan_dir: str = "center",
) -> None:
    frames = int(duration_sec * FPS)
    if pan_dir == "left":
        x_expr = "iw/2-(iw/zoom/2)-on*0.22"
    elif pan_dir == "right":
        x_expr = "iw/2-(iw/zoom/2)+on*0.22"
    else:
        x_expr = "iw/2-(iw/zoom/2)"

    vf = (
        f"scale=2560:1600,"
        f"zoompan=z='min(zoom+{zoom_rate},1.12)':x='{x_expr}':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-vf",
            vf,
            "-t",
            f"{duration_sec:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
        capture_output=True,
    )


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is required to build spatialforge-demo.mp4")

    # Complete product-perspective user journey (6 real captured shots)
    journey = [
        (
            MEDIA_DIR / "store-01-capture-pipeline.png",
            "STEP 1 · CAPTURE",
            "45s Phone Video -> Blur/Privacy Filter -> Colab A100 3DGS",
            3.8,
            "center",
            True,
        ),
        (
            MEDIA_DIR / "store-02-rider-route.png",
            "STEP 2 · RIDER ROUTE",
            "3D Floor Path to Pickup A04 · MID LOD (-71.5% Data)",
            4.2,
            "right",
            False,
        ),
        (
            MEDIA_DIR / "store-03-rider-walkthrough.png",
            "STEP 3 · WALKTHROUGH",
            "1.55m First-Person Guidance (16.8m · ~20s to Pickup)",
            4.0,
            "center",
            True,
        ),
        (
            MEDIA_DIR / "store-04-consumer-kitchen.png",
            "STEP 4 · KITCHEN AUDIT",
            "HIGH LOD · 304 Stainless Kitchen (Grade A · 98/100)",
            4.2,
            "left",
            False,
        ),
        (
            MEDIA_DIR / "store-05-bistro-dark.png",
            "STEP 5 · EDGE GATEWAY",
            "CBD B2 Bistro · Go Gateway Lunch-Peak Serving · 0 Collisions",
            3.8,
            "right",
            False,
        ),
        (
            MEDIA_DIR / "store-06-bakery-light.png",
            "STEP 6 · LIGHT GALLERY",
            "Artisan Bakery · Dual Dark/Light UI · 113 FPS WebGL2",
            4.0,
            "left",
            False,
        ),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        clips: list[Path] = []
        annotated_frames: list[Path] = []

        # Intro card
        intro_png = tmp_dir / "00_intro.png"
        _make_card(
            "SpatialForge",
            "Smartphone Video -> 3D Offline Store Map Engine",
            "Last-100m Delivery Rider Navigation  ·  Consumer 3D Open-Kitchen Audit  ·  Colab Pro+ A100 & Go Gateway",
        ).save(intro_png)
        intro_mp4 = tmp_dir / "00_intro.mp4"
        _render_clip_with_motion(intro_png, intro_mp4, duration_sec=2.4, zoom_rate=0.0004)
        clips.append(intro_mp4)

        for idx, (src_png, tag, cap, dur, pan, bottom) in enumerate(journey, start=1):
            base_img = Image.open(src_png).convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            annotated = _overlay_step_pill(base_img, tag, cap, bottom=bottom)
            ann_png = tmp_dir / f"{idx:02d}_step.png"
            annotated.save(ann_png)
            annotated_frames.append(ann_png)
            clip_mp4 = tmp_dir / f"{idx:02d}_step.mp4"
            _render_clip_with_motion(ann_png, clip_mp4, duration_sec=dur, zoom_rate=0.0007, pan_dir=pan)
            clips.append(clip_mp4)

        # Outro card
        outro_png = tmp_dir / "99_outro.png"
        _make_card(
            "Out-of-the-Box End-Cloud Stack",
            "Run ./dist/spatialforge-gateway  or  colab/04_3dgs_hybrid_fusion.ipynb",
            "github.com/yangling-happy/SpatialForge  ·  $0 Extra API Cost  ·  MIT License",
        ).save(outro_png)
        outro_mp4 = tmp_dir / "99_outro.mp4"
        _render_clip_with_motion(outro_png, outro_mp4, duration_sec=2.4, zoom_rate=0.0003)
        clips.append(outro_mp4)

        # Stitch MP4 with smooth xfade transitions
        durations = [2.4, *[j[3] for j in journey], 2.4]
        fade = 0.45
        inputs = []
        for c in clips:
            inputs.extend(["-i", str(c)])

        filter_parts = []
        offset = durations[0] - fade
        prev_label = "[0:v]"
        for i in range(1, len(clips)):
            out_label = f"[v{i}]" if i < len(clips) - 1 else "[vout]"
            filter_parts.append(
                f"{prev_label}[{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.2f}{out_label}"
            )
            prev_label = out_label
            offset += durations[i] - fade

        out_video = MEDIA_DIR / "spatialforge-demo.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                *inputs,
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                "[vout]",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "22",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out_video),
            ],
            check=True,
            capture_output=True,
        )

        # Build crisp Product-Perspective User-Flow GIF (840x525 with smooth crossfades, <5MB for fast README loading)
        gif_imgs = [
            Image.open(p).convert("RGB").resize((840, 525), Image.Resampling.LANCZOS)
            for p in annotated_frames
        ]
        gif_frames = []
        gif_durs = []
        for i, cur in enumerate(gif_imgs):
            nxt = gif_imgs[(i + 1) % len(gif_imgs)]
            gif_frames.append(cur)
            gif_durs.append(2200)
            for step in range(1, 3):
                gif_frames.append(Image.blend(cur, nxt, step / 3.0))
                gif_durs.append(95)

        out_gif = MEDIA_DIR / "product-user-flow.gif"
        gif_frames[0].save(
            out_gif,
            save_all=True,
            append_images=gif_frames[1:],
            duration=gif_durs,
            loop=0,
            optimize=True,
        )
        print(
            f"Built {out_video} ({out_video.stat().st_size / (1024*1024):.2f} MB) and "
            f"{out_gif} ({out_gif.stat().st_size / (1024*1024):.2f} MB)"
        )


if __name__ == "__main__":
    main()
