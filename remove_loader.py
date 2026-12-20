from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Find and remove the loader script block
import re
pattern = re.compile(r'<script>\s*// Show "thinking" state for long LLM calls.*?</script>', re.DOTALL)
new_html, n = pattern.subn('', html)

if n > 0:
    p.write_text(new_html, encoding="utf-8")
    print(f"✅ Removed loader script ({n} block) from index.html")
else:
    print("SKIP: loader script not found (already removed or never added)")

# Verify no window.fetch overrides remain
if "window.fetch = " in new_html:
    print("⚠️ WARNING: another fetch override still exists in index.html")
    # Find and show it
    for m in re.finditer(r'window\.fetch = .{0,100}', new_html):
        print("  → " + m.group(0))
else:
    print("✅ No window.fetch override left in index.html")
