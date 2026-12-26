"""
Local procedural image generator (Layer 1).
=========================================

Deterministic, offline, zero-dependency-beyond-Pillow art generation. Not a
diffusion model: it paints *structured* art from the prompt — radial mandala
symmetry for mandala/sacred-geometry prompts, layered abstract composition
otherwise, with a palette chosen by keyword or derived from the prompt hash.

A real AI backend (local SD server or cloud API) can supersede this via
core.media.image_backend; this stays the always-works offline floor.
"""
import os, uuid, base64, math, hashlib, colorsys, random
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
OUT = os.path.join(BASE, "workspace_downloads")
os.makedirs(OUT, exist_ok=True)

# Named palettes keyed off words that appear in prompts.
PALETTES = {
    "mandala": [(255, 196, 64), (233, 69, 96), (120, 72, 200), (64, 200, 180), (255, 120, 90)],
    "cosmic":  [(80, 60, 200), (200, 80, 220), (60, 160, 255), (255, 210, 120), (30, 40, 90)],
    "fire":    [(255, 90, 30), (255, 170, 40), (210, 40, 30), (255, 230, 120), (120, 20, 20)],
    "ocean":   [(30, 120, 200), (40, 200, 190), (20, 70, 140), (150, 230, 240), (10, 40, 80)],
    "forest":  [(60, 160, 80), (120, 200, 90), (30, 100, 60), (210, 200, 110), (20, 60, 40)],
    "neon":    [(255, 0, 150), (0, 255, 220), (120, 0, 255), (0, 180, 255), (255, 240, 60)],
}
_KEYWORDS = {
    "mandala": "mandala", "chakra": "mandala", "lotus": "mandala", "yantra": "mandala",
    "bhairav": "cosmic", "cosmic": "cosmic", "galaxy": "cosmic", "space": "cosmic",
    "star": "cosmic", "nebula": "cosmic", "fire": "fire", "flame": "fire", "sun": "fire",
    "lava": "fire", "ocean": "ocean", "sea": "ocean", "water": "ocean", "wave": "ocean",
    "forest": "forest", "tree": "forest", "leaf": "forest", "nature": "forest",
    "neon": "neon", "cyber": "neon", "synth": "neon",
}
_RADIAL_WORDS = ["mandala", "chakra", "lotus", "kaleid", "yantra", "bhairav",
                 "symmetry", "symmetric", "sacred", "geometr", "radial", "flower of life"]


def _font_path():
    for p in [
        os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeui.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]:
        if os.path.exists(p):
            return p
    return None


def _palette(prompt, rng):
    low = prompt.lower()
    for kw, name in _KEYWORDS.items():
        if kw in low:
            return list(PALETTES[name])
    # Derive a harmonious palette from the prompt hash (deterministic).
    base_h = (int(hashlib.md5(prompt.encode("utf-8")).hexdigest(), 16) % 360) / 360.0
    pal = []
    for off in (0.0, 0.08, -0.08, 0.5, 0.25):
        r, g, b = colorsys.hsv_to_rgb((base_h + off) % 1.0, 0.62, 0.92)
        pal.append((int(r * 255), int(g * 255), int(b * 255)))
    return pal


def _bg(W, H, palette, rng):
    """Radial gradient: dark rim to a palette-tinted core."""
    img = Image.new("RGBA", (W, H), palette[0] + (255,))
    d = ImageDraw.Draw(img)
    c1 = palette[0]
    c2 = (8, 10, 22)
    cx, cy = W / 2, H / 2
    maxr = math.hypot(W, H) / 2
    steps = 70
    for i in range(steps, 0, -1):
        t = i / steps
        col = tuple(int(c2[j] + (c1[j] - c2[j]) * (1 - t)) for j in range(3))
        rr = maxr * t
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (255,))
    return img


def _motif_tile(size, color, kind):
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    col = color + (160,)
    s = size
    if kind == "petal":
        td.ellipse([s * 0.36, s * 0.04, s * 0.64, s * 0.96], fill=col)
        td.ellipse([s * 0.44, s * 0.18, s * 0.56, s * 0.60], fill=(255, 255, 255, 60))
    elif kind == "diamond":
        td.polygon([(s / 2, s * 0.04), (s * 0.92, s / 2), (s / 2, s * 0.96), (s * 0.08, s / 2)], fill=col)
    elif kind == "circle":
        td.ellipse([s * 0.18, s * 0.18, s * 0.82, s * 0.82], fill=col)
        td.ellipse([s * 0.34, s * 0.34, s * 0.66, s * 0.66], fill=(0, 0, 0, 70))
    else:  # teardrop
        td.ellipse([s * 0.30, s * 0.30, s * 0.70, s * 0.96], fill=col)
        td.polygon([(s / 2, s * 0.02), (s * 0.70, s * 0.5), (s * 0.30, s * 0.5)], fill=col)
    return tile


def _draw_mandala(img, palette, rng):
    W, H = img.size
    cx, cy = W / 2.0, H / 2.0
    maxr = min(W, H) * 0.46
    rings = rng.randint(4, 6)
    for k in range(rings):
        rr = maxr * (k + 1) / rings
        n = rng.choice([8, 12, 16, 24])
        kind = rng.choice(["petal", "diamond", "circle", "teardrop", "petal"])
        color = rng.choice(palette)
        tsize = max(16, int(maxr * 0.55 / (1 + k * 0.35)))
        tile = _motif_tile(tsize, color, kind)
        for i in range(n):
            ang = 360.0 * i / n
            rot = tile.rotate(-ang + 90, expand=True, resample=Image.BICUBIC)
            px = cx + rr * math.cos(math.radians(ang)) - rot.width / 2.0
            py = cy + rr * math.sin(math.radians(ang)) - rot.height / 2.0
            img.paste(rot, (int(px), int(py)), rot)
    # Concentric ring outlines tie the layers together.
    d = ImageDraw.Draw(img)
    for k in range(1, rings + 2):
        rr = maxr * k / (rings + 1)
        col = rng.choice(palette) + (90,)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=2)
    # Central bloom.
    for cr, a in ((maxr * 0.16, 180), (maxr * 0.10, 230), (maxr * 0.05, 255)):
        col = rng.choice(palette) + (a,)
        d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=col)


def _draw_abstract(img, palette, rng):
    W, H = img.size
    for _ in range(rng.randint(18, 28)):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        x, y = rng.randint(0, W), rng.randint(0, H)
        r = rng.randint(W // 12, W // 4)
        col = rng.choice(palette) + (rng.randint(55, 125),)
        shape = rng.choice(["circle", "tri", "rect", "circle"])
        if shape == "circle":
            ld.ellipse([x - r, y - r, x + r, y + r], fill=col)
        elif shape == "tri":
            ld.polygon([(x, y - r), (x - r, y + r), (x + r, y + r)], fill=col)
        else:
            ld.rectangle([x - r, y - int(r * 0.6), x + r, y + int(r * 0.6)], fill=col)
        img.alpha_composite(layer)


def render_image(prompt, width=768, height=768, caption=True):
    """Build and return the procedural RGB PIL image for `prompt` (no file I/O).
    Shared by render_card (still art) and the video generator (animated art)."""
    prompt = (prompt or "untitled").strip() or "untitled"
    rng = random.Random(prompt)
    W, H = int(width), int(height)
    palette = _palette(prompt, rng)
    img = _bg(W, H, palette, rng)

    if any(w in prompt.lower() for w in _RADIAL_WORDS):
        _draw_mandala(img, palette, rng)
    else:
        _draw_abstract(img, palette, rng)

    img = img.filter(ImageFilter.GaussianBlur(0.5))
    out = img.convert("RGB")

    if caption:
        d = ImageDraw.Draw(out, "RGBA")
        d.rectangle([0, H - 40, W, H], fill=(0, 0, 0, 150))
        try:
            from PIL import ImageFont
            fp = _font_path()
            font = ImageFont.truetype(fp, 22) if fp else None
        except Exception:
            font = None
        d.text((16, H - 31), prompt[:64], font=font, fill=(236, 238, 248))
    return out


def is_radial(prompt):
    return any(w in (prompt or "").lower() for w in _RADIAL_WORDS)


def render_card(prompt, style=None, width=768, height=768):
    """Render a deterministic procedural image for `prompt`. Returns
    (data_uri, path). Never raises for a normal prompt."""
    out = render_image(prompt, width, height)
    path = os.path.join(OUT, "%s.png" % uuid.uuid4().hex)
    out.save(path, "PNG")
    with open(path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode()
    return "data:image/png;base64," + b64, path
