from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
if "scroll_repair.js" not in html:
    html = html.replace("</body>", '<script src="/ui/scroll_repair.js"></script>\n</body>')
    p.write_text(html, encoding="utf-8")
    print("Injected scroll_repair.js into index.html")
else:
    print("SKIP: already injected")
