from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove the two broken script tags
for f in ["scroll_repair.js", "tool_add_bar.js"]:
    html = html.replace(f'<script src="/ui/{f}"></script>\n', '')
    html = html.replace(f'<script src="/ui/{f}"></script>', '')

p.write_text(html, encoding="utf-8")
print("Removed scroll_repair.js and tool_add_bar.js from index.html")

# Empty the JS files with no-op content so they never load anything harmful
noop = "(function(){'use strict';/* disabled - UI layout reverted */})();\n"
Path("ui/scroll_repair.js").write_text(noop, encoding="utf-8")
Path("ui/tool_add_bar.js").write_text(noop, encoding="utf-8")
print("Emptied scroll_repair.js and tool_add_bar.js")

# Verify what's left
import re
scripts = re.findall(r'<script[^>]*>', html)
print("\nRemaining script tags:")
for s in scripts:
    print("  " + s)
