from pathlib import Path
import re

print("=" * 70)
print("1. IMAGE ENDPOINTS IN main.py")
print("=" * 70)
m = Path("main.py").read_text(encoding="utf-8")
# Find image endpoint definitions
for m_ in re.finditer(r'@app\.post\("/api/(?:image|generate/image)"\)[\s\S]*?(?=\n@app\.|\Z)', m):
    block = m_.group(0)
    # Print first 30 lines of each
    for line in block.split("\n")[:32]:
        print(line)

print()
print("=" * 70)
print("2. runImage / image JS in index.html")
print("=" * 70)
h = Path("ui/index.html").read_text(encoding="utf-8")
# Find function runImage or similar
for m_ in re.finditer(r'(function\s+runImage[\s\S]*?\n\s{4}\})', h):
    print(m_.group(0))
    print("---")

# Find fetch call to /api/image
for m_ in re.finditer(r'(fetch\([^)]*?/api/(?:image|generate/image)[^)]*?\)[\s\S]{0,400})', h):
    print(m_.group(0))
    print("---")

# Also try to find the style element ID
print()
print("=" * 70)
print("3. Image Studio HTML structure (image panel)")
print("=" * 70)
idx = h.find('id="panel-image"')
if idx > 0:
    end = h.find('id="panel-video"', idx)
    print(h[idx:end][:2500])
