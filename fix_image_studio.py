from pathlib import Path

# Update the /api/generate/image endpoint to accept style/resolution
p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Make sure payload passes style through
if '"style": style' not in src:
    src = src.replace(
        'full_prompt = f"{prompt}, {style}, high detail, 8k"',
        'resolution = payload.style or "1024x1024"\n    if "x" in resolution:\n        w, h = resolution.split("x")\n    else:\n        w, h = "1024", "1024"\n    style_suffix = "high detail, 8k" if style == "photorealistic" else style\n    full_prompt = f"{prompt}, {style_suffix}"'
    )
    # Also handle width/height in URL
    src = src.replace(
        'url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true&seed={seed}"',
        'url = f"https://image.pollinations.ai/prompt/{encoded}?width={w}&height={h}&nologo=true&seed={seed}"'
    )
    p.write_text(src, encoding="utf-8")
    print("✅ Updated /api/generate/image for style + resolution")
else:
    print("SKIP: already updated")

# Now update the UI select dropdown
p2 = Path("ui/index.html")
html = p2.read_text(encoding="utf-8")

new_styles = '''<option value="Photorealistic">Photorealistic</option>
                                    <option value="Anime">Anime</option>
                                    <option value="Cyberpunk Neon">Cyberpunk Neon</option>
                                    <option value="Oil Painting">Oil Painting</option>
                                    <option value="Watercolor">Watercolor</option>
                                    <option value="Digital Art">Digital Art</option>
                                    <option value="Sketch">Pencil Sketch</option>
                                    <option value="3D Render">3D Render (Blender style)</option>
                                    <option value="Pixel Art">Pixel Art</option>
                                    <option value="Comic Book">Comic Book</option>
                                    <option value="Fantasy Art">Fantasy Art</option>
                                    <option value="Sci-Fi">Sci-Fi / Space</option>
                                    <option value="Steampunk">Steampunk</option>
                                    <option value="Minimalist">Minimalist</option>
                                    <option value="Vaporwave">Vaporwave</option>
                                    <option value="Studio Ghibli">Studio Ghibli Style</option>
                                    <option value="Low Poly">Low Poly</option>
                                    <option value="Isometric">Isometric</option>
                                    <option value="Cinematic">Cinematic</option>
                                    <option value="Concept Art">Concept Art</option>'''

new_res = '''<option value="512x512">512 x 512 (Fast)</option>
                                    <option value="1024x1024" selected>1024 x 1024 (Standard)</option>
                                    <option value="1280x720">1280 x 720 (HD Landscape)</option>
                                    <option value="720x1280">720 x 1280 (HD Portrait)</option>
                                    <option value="1920x1080">1920 x 1080 (Full HD)</option>
                                    <option value="1080x1920">1080 x 1920 (Full HD Portrait)</option>'''

# Find the style select in panel-image
import re
# Look for the style <select> — find all options in the image studio panel
pattern = re.compile(
    r'(<select[^>]*id=["\']?[^>]*style[^>]*>)([\s\S]*?)(</select>)',
    re.IGNORECASE
)

def replace_style(m):
    opening = m.group(1)
    closing = m.group(3)
    return opening + "\n                                    " + new_styles + "\n                                " + closing

new_html, n1 = pattern.subn(replace_style, html, count=1)
print(f"Style replacements: {n1}")

# Find the Photorealistic select specifically
if "Photorealistic" in html and "Watercolor" not in html:
    # Find the select containing Photorealistic and replace
    pattern2 = re.compile(
        r'<select([^>]*)>([\s\S]*?Photorealistic[\s\S]*?)</select>',
        re.IGNORECASE
    )
    def replace_photoreal(m):
        return '<select' + m.group(1) + '>\n                                    ' + new_styles + '\n                                </select>'
    new_html, n2 = pattern2.subn(replace_photoreal, html, count=1)
    print(f"Photorealistic select replacements: {n2}")
    new_html = new_html if n2 > 0 else html
else:
    new_html = new_html if n1 > 0 else html

p2.write_text(new_html, encoding="utf-8")
print("✅ Image studio styles expanded" if new_html != html else "⚠️ Could not find style select")
