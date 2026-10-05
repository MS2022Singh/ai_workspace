import re
from pathlib import Path

p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Match existing /api/logs block
pattern = re.compile(r'@app\.get\("/api/logs"\)[\s\S]*?(?=\n@app\.|\Z)', re.MULTILINE)

# SAFE version — no nested double quotes anywhere
new_logs = (
    '@app.get("/api/logs")\n'
    'async def get_logs():\n'
    '    try:\n'
    '        from core.events.bus import event_bus\n'
    '        return {\n'
    '            "logs": event_bus.get_logs(),\n'
    '            "state": event_bus.state,\n'
    '            "count": len(event_bus.logs)\n'
    '        }\n'
    '    except Exception as e:\n'
    '        return {\n'
    '            "logs": [\n'
    '                "[FALLBACK] EventBus unavailable: " + str(e),\n'
    "                \"[FALLBACK] Verify core/events/bus.py exports 'event_bus' at module level\",\n"
    '                "[FALLBACK] Restart uvicorn after fixing"\n'
    '            ],\n'
    '            "state": "ERROR",\n'
    '            "count": 0\n'
    '        }\n'
)

new_src, n = pattern.subn(lambda m: new_logs, src, count=1)
if n > 0:
    # Verify before writing
    import ast
    ast.parse(new_src)
    p.write_text(new_src, encoding="utf-8")
    print("PATCHED: /api/logs (safe, no nested quotes) — syntax verified")
else:
    print("SKIP: /api/logs block not found")
