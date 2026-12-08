"""Build an edited, Apple-minimalist H.264 MP4 showcase reel and preview GIF using Pillow + ffmpeg."""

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

    # Subtle architectural border line
    draw.rounded_rectangle([44, 44, WIDTH - 44, HEIGHT - 44], radius=18, outline=(39, 39, 42), width=2)

    f_title = _load_font(62, bold=True)
    f_sub = _load_font(24, bold=False)
    f_foot = _load_font(16, bold=False)

    tb = draw.textbbox((0, 0), title, font=f_title)
    tw = tb[2] - tb[0]
    draw.text(((WIDTH - tw) // 2, HEIGHT // 2 - 74), title, fill=(250, 250, 250), font=f_title)

    sb = draw.textbbox((0, 0), subtitle, font=f_sub)
    sw = sb[2] - sb[0]
    draw.text(((WIDTH - sw) // 2, HEIGHT // 2 + 12), subtitle, fill=(161, 161, 170), font=f_sub)

    fb = draw.textbbox((0, 0), footer, font=f_foot)
    fw = fb[2] - fb[0]
    draw.text(((WIDTH - fw) // 2, HEIGHT - 108), footer, fill=(113, 113, 122), font=f_foot)
    return img


def _overlay_lower_third(img: Image.Image, chapter: str, caption: str) -> Image.Image:
    out = img.copy().convert("RGBA")
    overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Clean Apple-style floating caption pill at top-center below header
    f_ch = _load_font(13, bold=True)
    f_cap = _load_font(14, bold=False)

    text_combined = f"{chapter}   |   {caption}"
    tb = draw.textbbox((0, 0), text_combined, font=f_cap)
    tw = tb[2] - tb[0]
    box_w = tw + 44
    x0 = (WIDTH - box_w) // 2
    y0 = 76
    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + 34],
        radius=17,
        fill=(9, 9, 11, 212),
        outline=(255, 255, 255, 42),
        width=1,
    )
    draw.text((x0 + 22, y0 + 9), chapter, fill=(250, 250, 250, 255), font=f_ch)
    cb = draw.textbbox((0, 0), chapter + "   |   ", font=f_ch)
    draw.text((x0 + 22 + (cb[2] - cb[0]), y0 + 9), caption, fill=(212, 212, 216, 255), font=f_cap)

    return Image.alpha_composite(out, overlay).convert("RGB")


def _render_clip_with_motion(
    image_path: Path,
    out_mp4: Path,
    duration_sec: float,
    zoom_rate: float = 0.0008,
    pan_dir: str = "center",
) -> None:
    frames = int(duration_sec * FPS)
    if pan_dir == "left":
        x_expr = "iw/2-(iw/zoom/2)-on*0.25"
    elif pan_dir == "right":
        x_expr = "iw/2-(iw/zoom/2)+on*0.25"
    else:
        x_expr = "iw/2-(iw/zoom/2)"

    vf = (
        f"scale=2560:1600,"
        f"zoompan=z='min(zoom+{zoom_rate},1.14)':x='{x_expr}':y='ih/2-(ih/zoom/2)':"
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

    scenes = [
        (
            MEDIA_DIR / "scene-milanese-atelier.png",
            "01 · MILANESE ATELIER",
            "10 Photorealistic PBR Assets · Walnut Grain + Poly Haven HDRI · 121K Tris @ 120 FPS",
            4.2,
            "right",
        ),
        (
            MEDIA_DIR / "scene-tactical-foundry.png",
            "02 · TACTICAL FOUNDRY",
            "11 Layered Assets · Brushed Gunmetal + Industrial HDRI · 0 AABB Collisions",
            4.2,
            "left",
        ),
        (
            MEDIA_DIR / "scene-spatial-focus-mid.png",
            "03 · SPATIAL FOCUS & ADAPTIVE LOD",
            "Bilingual NL Camera Fly-To · MID LOD -70.4% Payload · 83ms Draco Load",
            4.2,
            "center",
        ),
        (
            MEDIA_DIR / "scene-curator-light.png",
            "04 · DUAL LIGHT & DARK GALLERY UI",
            "Apple / Vercel Minimalist Design · KMP Core · Android / iOS / PC / Web",
            4.2,
            "right",
        ),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        clips: list[Path] = []

        # Intro card
        intro_png = tmp_dir / "00_intro.png"
        _make_card(
            "SpatialForge",
            "End-to-Cloud AI 3D Spatial Creation & Adaptive LOD Engine",
            "Colab Pro+ A100  ·  Go Edge Gateway  ·  Kotlin Multiplatform  ·  Android / iOS / PC / Web",
        ).save(intro_png)
        intro_mp4 = tmp_dir / "00_intro.mp4"
        _render_clip_with_motion(intro_png, intro_mp4, duration_sec=2.4, zoom_rate=0.0004)
        clips.append(intro_mp4)

        # 4 real rendered scenes with subtle lower-third annotations
        for idx, (src_png, ch, cap, dur, pan) in enumerate(scenes, start=1):
            base_img = Image.open(src_png).convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            annotated = _overlay_lower_third(base_img, ch, cap)
            ann_png = tmp_dir / f"{idx:02d}_scene.png"
            annotated.save(ann_png)
            clip_mp4 = tmp_dir / f"{idx:02d}_scene.mp4"
            _render_clip_with_motion(ann_png, clip_mp4, duration_sec=dur, zoom_rate=0.0009, pan_dir=pan)
            clips.append(clip_mp4)

        # Outro card
        outro_png = tmp_dir / "99_outro.png"
        _make_card(
            "Zero-GPU Out-of-the-Box",
            "Run ./scripts/launch_showcase.sh  or  ./dist/spatialforge-gateway",
            "github.com/yangling-happy/SpatialForge  ·  MIT License",
        ).save(outro_png)
        outro_mp4 = tmp_dir / "99_outro.mp4"
        _render_clip_with_motion(outro_png, outro_mp4, duration_sec=2.4, zoom_rate=0.0003)
        clips.append(outro_mp4)

        # Stitch with smooth xfade transitions via ffmpeg filter_complex
        durations = [2.4, 4.2, 4.2, 4.2, 4.2, 2.4]
        fade = 0.5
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

        # Also produce a compact crisp animated GIF directly from the 4 real rendered scenes
        gif_imgs = [
            Image.open(s[0]).convert("RGB").resize((920, 575), Image.Resampling.LANCZOS)
            for s in scenes
        ]
        gif_frames = []
        gif_durs = []
        for i, cur in enumerate(gif_imgs):
            nxt = gif_imgs[(i + 1) % len(gif_imgs)]
            gif_frames.append(cur)
            gif_durs.append(1800)
            for step in range(1, 5):
                gif_frames.append(Image.blend(cur, nxt, step / 5.0))
                gif_durs.append(85)

        out_gif = MEDIA_DIR / "demo-walkthrough.gif"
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
            f"{out_gif} ({out_gif.stat().st_size / 1024:.1f} KB)"
        )


if __name__ == "__main__":
    main()
