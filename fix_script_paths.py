from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
for f in ["action_toolbar.js", "tool_add_bar.js", "image_renderer.js", "scroll_repair.js"]:
    html = html.replace(f'src="{f}"', f'src="/ui/{f}"')
    html = html.replace(f"src='{f}'", f"src='/ui/{f}'")
p.write_text(html, encoding="utf-8")
print("Fixed script paths")
