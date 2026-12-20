from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
if "editors.js" not in html:
    html = html.replace("</body>", '<script src="/ui/editors.js"></script>\n</body>', 1)
    p.write_text(html, encoding="utf-8")
    print("✅ Injected editors.js")
else:
    print("SKIP: already present")
