from pathlib import Path
import re

p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Guard: don't run if already damaged
if html.count('<div id="panel-') < 15:
    print("🛑 ABORT: index.html looks damaged (fewer than 15 panels). Restore first.")
    raise SystemExit(1)

new_styles = "\n".join([
    '                                    <option value="Photorealistic">Photorealistic</option>',
    '                                    <option value="Anime">Anime</option>',
    '                                    <option value="Cyberpunk Neon">Cyberpunk Neon</option>',
    '                                    <option value="Oil Painting">Oil Painting</option>',
    '                                    <option value="Watercolor">Watercolor</option>',
    '                                    <option value="Digital Art">Digital Art</option>',
    '                                    <option value="Pencil Sketch">Pencil Sketch</option>',
    '                                    <option value="3D Render">3D Render</option>',
    '                                    <option value="Pixel Art">Pixel Art</option>',
    '                                    <option value="Comic Book">Comic Book</option>',
    '                                    <option value="Fantasy Art">Fantasy Art</option>',
    '                                    <option value="Sci-Fi Space">Sci-Fi Space</option>',
    '                                    <option value="Steampunk">Steampunk</option>',
    '                                    <option value="Minimalist">Minimalist</option>',
    '                                    <option value="Vaporwave">Vaporwave</option>',
    '                                    <option value="Studio Ghibli">Studio Ghibli</option>',
    '                                    <option value="Low Poly">Low Poly</option>',
    '                                    <option value="Isometric">Isometric</option>',
    '                                    <option value="Cinematic">Cinematic</option>',
    '                                    <option value="Concept Art">Concept Art</option>',
])

# PRECISE pattern: a <select> that CONTAINS Photorealistic and NO other </select> between
pattern = re.compile(
    r'(<select\b[^>]*>)((?:(?!</select>)[\s\S])*?<option[^>]*>\s*Photorealistic\s*</option>(?:(?!</select>)[\s\S])*?)(</select>)',
    re.IGNORECASE
)

def repl(m):
    opening, _inner, closing = m.group(1), m.group(2), m.group(3)
    return opening + "\n" + new_styles + "\n                                " + closing

new_html, n = pattern.subn(repl, html, count=1)

if n > 0:
    # Sanity check before writing
    if new_html.count('<div id="panel-') < 15:
        print("🛑 ABORT: replacement would damage layout. Not writing.")
        raise SystemExit(1)
    p.write_text(new_html, encoding="utf-8")
    print(f"✅ Style select expanded ({n} replacement)")
else:
    print("No matching <select> with Photorealistic found — image studio may already be updated or restructured")
