import json, subprocess
from pathlib import Path

BASE     = Path(__file__).resolve().parents[2]
TOOLS_DIR = BASE / "tools"
REGISTRY  = BASE / "catalog" / "tools_registry.json"
RUNNABLE  = ("main.py", "cli.py", "app.py", "run.py")

def scan():
    found = []
    if not TOOLS_DIR.exists():
        return found
    for entry in TOOLS_DIR.iterdir():
        if not entry.is_dir():
            continue
        scripts = [s for s in RUNNABLE if (entry / s).exists()]
        readme  = next((entry / n for n in ("README.md", "readme.md", "README")
                        if (entry / n).exists()), None)
        found.append({
            "name": entry.name,
            "path": str(entry),
            "scripts": scripts,
            "has_readme": bool(readme),
            "readme": readme.read_text(encoding="utf-8", errors="replace")[:4000] if readme else "",
        })
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(found, indent=2), encoding="utf-8")
    return found

def execute(name, args, timeout=120):
    entry = TOOLS_DIR / name
    if not entry.exists() or not entry.is_dir():
        return {"status": "error", "msg": "tool not found"}
    script = next((s for s in RUNNABLE if (entry / s).exists()), None)
    if not script:
        return {"status": "error", "msg": "no runnable entrypoint"}
    cmd = ["python", str(entry / script)] + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, cwd=str(entry))
        return {"status": "ok", "stdout": p.stdout[-8000:],
                "stderr": p.stderr[-4000:], "code": p.returncode}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
