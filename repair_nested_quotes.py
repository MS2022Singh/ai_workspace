import re
from pathlib import Path

p = Path("main.py")
text = p.read_text(encoding="utf-8")

# --- Fix 1: Kill the broken FALLBACK line with nested quotes ---
# Replace any line containing the broken nested-quote pattern with a safe version
fixed_count = 0
lines = text.split("\n")
out_lines = []
for line in lines:
    if "FALLBACK] Run: python -c" in line and line.count('"') >= 3:
        # Preserve indentation
        indent = line[: len(line) - len(line.lstrip())]
        safe = indent + "\"[FALLBACK] Verify core/events/bus.py exports 'event_bus' at module level\","
        out_lines.append(safe)
        fixed_count += 1
    else:
        out_lines.append(line)
text = "\n".join(out_lines)
print(f"Fixed broken FALLBACK lines: {fixed_count}")

# --- Fix 2: Remove any duplicate /api/logs handlers ---
# Keep only the last /api/logs block in the file
pattern = re.compile(
    r'(@app\.get\("/api/logs"\)[\s\S]*?)(?=\n@app\.|\Z)',
    re.MULTILINE
)
matches = list(pattern.finditer(text))
if len(matches) > 1:
    print(f"Found {len(matches)} /api/logs handlers — keeping the last one")
    # Remove all but the last
    for m in reversed(matches[:-1]):
        text = text[: m.start()] + text[m.end():]

# --- Fix 3: Verify ---
try:
    import ast
    ast.parse(text)
    p.write_text(text, encoding="utf-8")
    print("VERIFY: main.py syntax OK")
except SyntaxError as e:
    print(f"VERIFY FAIL at line {e.lineno}: {e.msg}")
    ctx = text.split("\n")
    for k in range(max(0, e.lineno - 3), min(len(ctx), e.lineno + 2)):
        marker = " >> " if k + 1 == e.lineno else "    "
        print(f"{marker}{k+1}: {ctx[k]}")
    # Still write the fix so user can inspect
    p.write_text(text, encoding="utf-8")
