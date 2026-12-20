from pathlib import Path
import re
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Find sidebar nav items
print("=== SIDEBAR ITEMS ===")
for m in re.finditer(r'(<[^>]+(?:data-panel|data-tab|href="#panel)[^>]*>)([^<]{2,60})', html):
    print(f"  {m.group(0)[:120]}")

print("\n=== PANEL CONTAINERS ===")
for m in re.finditer(r'<(section|div)[^>]*(?:id|class)="[^"]*(?:panel|tab)[^"]*"[^>]*>', html):
    print(f"  {m.group(0)[:140]}")

print("\n=== TOTAL LINES ===", len(html.split(chr(10))))
