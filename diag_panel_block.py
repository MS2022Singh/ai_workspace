from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Extract full #panel-tools block
start = html.find('id="panel-tools"')
if start == -1:
    print("ERROR: #panel-tools not found")
else:
    # Go back to opening <
    start = html.rfind('<', 0, start)
    # Find the matching closing — scan for depth
    depth = 0
    i = start
    found_end = None
    while i < len(html):
        if html[i:i+4] == '<div':
            depth += 1
        elif html[i:i+6] == '</div>':
            depth -= 1
            if depth == 0:
                found_end = i + 6
                break
        i += 1
    if found_end:
        block = html[start:found_end]
        print(f"=== #panel-tools (full block, {len(block)} chars) ===")
        # Print first 3000 chars
        print(block[:3000])
        print("\n... [truncated] ...")
    else:
        print("Could not find matching </div>")
