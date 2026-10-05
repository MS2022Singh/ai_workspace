from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
if "image_renderer.js" not in html:
    html = html.replace("</body>", '<script src="/ui/image_renderer.js"></script>\n</body>')
    p.write_text(html, encoding="utf-8")
    print("Injected image_renderer.js")
else:
    print("SKIP: already present")
