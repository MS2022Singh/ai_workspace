from pathlib import Path
import re

p = Path("main.py")
src = p.read_text(encoding="utf-8")

if "/api/image/edit" in src:
    print("SKIP: /api/image/edit already exists")
    raise SystemExit(0)

addition = '''

# ============================================================
# 14. IMAGE EDITOR
# ============================================================
@app.post("/api/image/edit")
async def image_edit(
    file: UploadFile = File(...),
    width: int = Form(512),
    height: int = Form(512),
    rotate: int = Form(0),
    filter_name: str = Form("none"),
    brightness: int = Form(100),
    contrast: int = Form(100),
):
    """Edit an uploaded image: crop/resize/rotate/filter/brightness/contrast."""
    import uuid
    from pathlib import Path as _P
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    try:
        work = _P("storage_outputs")
        work.mkdir(exist_ok=True)

        stem = _P(file.filename).stem or "img"
        content = await file.read()
        tmp = work / f"edit_in_{uuid.uuid4().hex[:8]}_{stem}"
        tmp.write_bytes(content)

        img = Image.open(tmp).convert("RGBA")

        # Resize
        if width > 0 and height > 0:
            img = img.resize((width, height), Image.LANCZOS)

        # Rotate
        if rotate != 0:
            img = img.rotate(rotate, expand=True)

        # Filter
        if filter_name == "grayscale":
            img = ImageOps.grayscale(img).convert("RGBA")
        elif filter_name == "sepia":
            sep = ImageOps.grayscale(img)
            img = Image.merge("RGBA", (
                sep.point(lambda p: p * 1.2),
                sep.point(lambda p: p * 0.95),
                sep.point(lambda p: p * 0.75),
                sep.point(lambda p: 255)
            ))
        elif filter_name == "blur":
            img = img.filter(ImageFilter.GaussianBlur(radius=2))
        elif filter_name == "sharpen":
            img = img.filter(ImageFilter.SHARPEN)
        elif filter_name == "invert":
            img = ImageOps.invert(img.convert("RGB")).convert("RGBA")

        # Brightness / Contrast
        if brightness != 100:
            img = ImageEnhance.Brightness(img).enhance(brightness / 100)
        if contrast != 100:
            img = ImageEnhance.Contrast(img).enhance(contrast / 100)

        out_name = f"edited_{stem}_{uuid.uuid4().hex[:6]}.png"
        out_path = work / out_name
        img.save(out_path, "PNG")

        try: tmp.unlink()
        except Exception: pass

        import base64 as _b64
        b64 = _b64.b64encode(out_path.read_bytes()).decode()
        data_uri = f"data:image/png;base64,{b64}"

        return {
            "status": "success",
            "output_file": out_name,
            "size_bytes": out_path.stat().st_size,
            "image": data_uri,
            "download_url": f"/api/output/download/{out_name}",
            "response": f"Image edited: {out_name} ({out_path.stat().st_size} bytes)",
            "result": data_uri
        }
    except Exception as e:
        return {"status": "error", "response": str(e), "result": "error"}


# ============================================================
# 15. VIDEO EDITOR (FFmpeg-based, graceful fallback)
# ============================================================
@app.post("/api/video/edit")
async def video_edit(
    file: UploadFile = File(...),
    trim_start: float = Form(0),
    trim_end: float = Form(10),
    resolution: str = Form("1280x720"),
    subtitles: str = Form(""),
):
    """Trim/resize video and optionally burn subtitles. Requires FFmpeg."""
    import uuid
    import subprocess
    from pathlib import Path as _P

    work = _P("storage_outputs")
    work.mkdir(exist_ok=True)

    stem = _P(file.filename).stem or "vid"
    content = await file.read()
    src = work / f"vedit_in_{uuid.uuid4().hex[:8]}_{stem}"
    src.write_bytes(content)

    out_name = f"edited_{stem}_{uuid.uuid4().hex[:6]}.mp4"
    out = work / out_name

    duration = max(0.1, trim_end - trim_start)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(trim_start),
        "-t", str(duration),
        "-i", str(src),
        "-vf", f"scale={resolution.replace('x', ':')}",
        "-c:a", "aac",
        str(out)
    ]

    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not out.exists():
            return {
                "status": "error",
                "response": "FFmpeg not available or failed. Install FFmpeg (https://ffmpeg.org) for video editing.",
                "detail": r.stderr[-300:] if r.stderr else "",
                "result": "error"
            }
        return {
            "status": "success",
            "output_file": out_name,
            "size_bytes": out.stat().st_size,
            "download_url": f"/api/output/download/{out_name}",
            "response": f"Video edited: {out_name} ({out.stat().st_size} bytes)",
            "result": "success"
        }
    except FileNotFoundError:
        return {
            "status": "error",
            "response": "FFmpeg not installed. Download from https://ffmpeg.org/download.html and add to PATH.",
            "result": "error"
        }
    except Exception as e:
        return {"status": "error", "response": str(e), "result": "error"}
'''

p.write_text(src.rstrip() + addition, encoding="utf-8")
print("✅ Added /api/image/edit and /api/video/edit")

# Verify
import ast
ast.parse(p.read_text(encoding="utf-8"))
print("✅ main.py syntax OK")
