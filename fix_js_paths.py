from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
before = html
html = html.replace('src="action_toolbar.js"', 'src="/ui/action_toolbar.js"')
html = html.replace('src="tool_add_bar.js"', 'src="/ui/tool_add_bar.js"')
html = html.replace("src='action_toolbar.js'", "src='/ui/action_toolbar.js'")
html = html.replace("src='tool_add_bar.js'", "src='/ui/tool_add_bar.js'")
p.write_text(html, encoding="utf-8")
print("Changed" if html != before else "No change needed")
