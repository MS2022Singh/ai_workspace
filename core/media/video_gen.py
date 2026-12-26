"""
Local procedural video generator (Layer 1).
==========================================

Builds a short, seamless-looping clip from the procedural image art: a
spinning mandala for radial prompts, a slow turntable rotation with a gentle
brightness pulse otherwise. Frames are encoded to MP4 (h264) with ffmpeg,
which is present locally (imageio-ffmpeg on Windows, system ffmpeg here).

Offline, deterministic, no network. A real text-to-video backend can
supersede this via core.media.video_backend.
"""
import os, uuid, shutil, tempfile, subprocess
from PIL import Image, ImageEnhance, ImageDraw

from .image_gen import render_image, is_radial, OUT, _font_path


def _ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def render_clip(prompt, frames=48, fps=16, size=512):
    """Render a procedural looping clip for `prompt`.
    Returns (filename, path). Raises on ffmpeg failure (caller handles)."""
    prompt = (prompt or "untitled").strip() or "untitled"
    radial = is_radial(prompt)
    # Render the base OVERSIZED (1.5x) and uncaptioned so that a full rotation
    # always fills the center-cropped frame (no dark corners), and the caption
    # can be drawn upright on each final frame instead of spinning with it.
    over = int(size * 1.5)
    big = render_image(prompt, over, over, caption=False).convert("RGB")

    try:
        from PIL import ImageFont
        fp = _font_path()
        font = ImageFont.truetype(fp, 20) if fp else None
    except Exception:
        font = None

    tmp = tempfile.mkdtemp(prefix="aiws_vid_")
    try:
        for f in range(frames):
            t = f / float(frames)                 # 0..1 over the loop
            angle = 360.0 * t                     # full turn => seamless loop
            fr = big.rotate(angle, resample=Image.BICUBIC, center=(over / 2.0, over / 2.0))
            x0 = (over - size) // 2
            fr = fr.crop((x0, x0, x0 + size, x0 + size))
            if not radial:
                b = 0.88 + 0.24 * (0.5 - abs(0.5 - t)) * 2  # gentle pulse
                fr = ImageEnhance.Brightness(fr).enhance(b)
            # Upright caption bar.
            d = ImageDraw.Draw(fr, "RGBA")
            d.rectangle([0, size - 34, size, size], fill=(0, 0, 0, 150))
            d.text((14, size - 27), prompt[:60], font=font, fill=(236, 238, 248))
            fr.save(os.path.join(tmp, "f%04d.png" % f), "PNG")

        name = "%s.mp4" % uuid.uuid4().hex
        out_path = os.path.join(OUT, name)
        cmd = [
            _ffmpeg_exe(), "-y", "-framerate", str(fps),
            "-i", os.path.join(tmp, "f%04d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", "-loglevel", "error", out_path,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not os.path.exists(out_path):
            raise RuntimeError((proc.stderr or "ffmpeg failed").strip()[:200])
        return name, out_path
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
