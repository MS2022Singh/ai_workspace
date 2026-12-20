from pathlib import Path
import re

print("=" * 70)
print("ENGINE.PY — actual _call function")
print("=" * 70)
e = Path("core/llm/engine.py").read_bytes().decode("utf-8-sig")
# Print lines 30-70
lines = e.split("\n")
for i, line in enumerate(lines[30:75], start=31):
    print(f"{i:3}: {line}")

print()
print("=" * 70)
print("INDEX.HTML — chat panel structure (first 60 lines of panel-chat)")
print("=" * 70)
h = Path("ui/index.html").read_text(encoding="utf-8")
# Find panel-chat
idx = h.find('id="panel-chat"')
if idx > 0:
    end = h.find('id="panel-discussion"', idx)
    chunk = h[idx:end][:3000]
    print(chunk)

print()
print("=" * 70)
print("CHAT OUTPUT ELEMENT — where does the response land?")
print("=" * 70)
# Look for the JS that writes to chatStream
for m in re.finditer(r"(chatStream|addMessage|appendChild)[^\n]{0,150}", h):
    print(f"  {m.group(0)[:150]}")
