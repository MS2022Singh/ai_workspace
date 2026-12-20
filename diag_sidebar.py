from pathlib import Path
import re
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

print("=== SIDEBAR NAV (first 40 lines) ===")
# Find the sidebar container and show 40 lines
match = re.search(r'(<aside[^>]*>|<nav[^>]*>|<div[^>]*(?:sidebar|nav-list|command-panel)[^>]*>)', html, re.IGNORECASE)
if match:
    start = match.start()
    # Show from sidebar opening to next 40 lines
    excerpt = html[start:start+3000]
    for i, line in enumerate(excerpt.split("\n")[:45]):
        print(f"  {i+1}: {line[:120]}")

print("\n=== HOW PANEL SWITCHING WORKS ===")
# Look for onclick, data attributes, or showPanel functions
for m in re.finditer(r'(onclick="[^"]{3,80}"|data-(?:panel|tab|view)="[^"]+"|function\s+show[A-Z]\w+)', html):
    print(f"  {m.group(0)[:120]}")
