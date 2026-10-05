from pathlib import Path
import re

p = Path("main.py")
src = p.read_text(encoding="utf-8")

if "_LAST_TOOLS_HIT" in src:
    print("SKIP: rate limiter already present")
    raise SystemExit(0)

# Add rate limiter to /api/tools/list
old_tools = re.search(r'@app\.get\("/api/tools/list"\)[\s\S]*?(?=\n@app\.|\Z)', src)
if not old_tools:
    print("ERROR: could not find /api/tools/list")
    raise SystemExit(1)

new_tools = '''# ── Rate limiter for tools list ──
import time as _time
_LAST_TOOLS_HIT = {"t": 0}
_TOOLS_CACHE = {"data": None}

@app.get("/api/tools/list")
async def list_tools():
    now = _time.time()
    # Return cached data if called less than 2 seconds ago
    if now - _LAST_TOOLS_HIT["t"] < 2.0 and _TOOLS_CACHE["data"] is not None:
        return _TOOLS_CACHE["data"]
    _LAST_TOOLS_HIT["t"] = now

    import json as _j
    from pathlib import Path as _P
    catalog_path = _P("catalog/registry/tools.json")
    if not catalog_path.exists():
        result = {"tools": [], "count": 0}
    else:
        catalog = _j.loads(catalog_path.read_text(encoding="utf-8"))
        result = {"tools": list(catalog.values()), "count": len(catalog)}
    _TOOLS_CACHE["data"] = result
    return result

'''

src = src[:old_tools.start()] + new_tools + src[old_tools.end():]
p.write_text(src, encoding="utf-8")
print("✅ Added 2-second rate limiter + cache to /api/tools/list")
