import os, uuid, base64
from PIL import Image, ImageDraw, ImageFilter
import random

BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
OUT = os.path.join(BASE, "workspace_downloads")
os.makedirs(OUT, exist_ok=True)

def render_card(prompt: str, style="photorealistic", width=1024, height=576):
    random.seed(prompt)
    img = Image.new("RGB", (width, height), (10, 15, 30))
    d = ImageDraw.Draw(img)
    
    colors = [(30, 60, 120), (120, 30, 120), (30, 120, 80)]
    if style == "cyberpunk": colors = [(255, 0, 150), (0, 255, 255), (100, 0, 255)]
    elif style == "anime": colors = [(255, 182, 193), (135, 206, 235), (255, 255, 224)]
    elif style == "oil_painting": colors = [(139, 69, 19), (85, 107, 47), (210, 180, 140)]
    
    for _ in range(40):
        c = random.choice(colors)
        x = random.randint(0, width)
        y = random.randint(0, height)
        r = random.randint(50, 300)
        d.ellipse([x-r, y-r, x+r, y+r], fill=c, outline=None)
        
    img = img.filter(ImageFilter.GaussianBlur(radius=40))
    d = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeuib.ttf"), 30)
    except:
        font = None
        
    d.text((30, height-60), f"Prompt: {prompt}", font=font, fill=(255, 255, 255))

    path = os.path.join(OUT, f"{uuid.uuid4().hex}.png")
    img.save(path, "PNG")
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    return "data:image/png;base64," + b64, path
