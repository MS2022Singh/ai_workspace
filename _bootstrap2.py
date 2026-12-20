# _bootstrap2.py — Milestones 4 (image), 5 (response modes),
#                 6 (permissions), 7 (device registry)
from pathlib import Path

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
FILES = {}

# ---------------------------------------------------------------------------
# P4 — Media: real image render
# ---------------------------------------------------------------------------
FILES[r"core\media\__init__.py"] = ""

FILES[r"core\media\image_gen.py"] = r'''import os, uuid, base64, textwrap
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[2] if False else None  # placeholder
import pathlib
BASE = pathlib.Path(__file__).resolve().parents[2]
OUT = BASE / "workspace_downloads"
OUT.mkdir(parents=True, exist_ok=True)
FONT_DIR = pathlib.Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
FONT_REG = str(FONT_DIR / "segoeui.ttf")
FONT_BOLD = str(FONT_DIR / "segoeuib.ttf")

def render_card(prompt: str, width=1024, height=576):
    img = Image.new("RGB", (width, height), (20, 24, 32))
    d = ImageDraw.Draw(img)
    try:
        f_title = ImageFont.truetype(FONT_BOLD, 30)
        f_body  = ImageFont.truetype(FONT_REG, 20)
    except OSError:
        f_title = f_body = ImageFont.load_default()
    d.rectangle([(0, 0), (width, 64)], fill=(40, 90, 160))
    d.text((20, 16), "Generated Image Card", font=f_title, fill=(255, 255, 255))
    wrapped = textwrap.fill(prompt, width=72)
    d.multiline_text((30, 100), wrapped, font=f_body, fill=(230, 230, 230), spacing=6)
    d.text((30, height - 40), "AI Workspace - local render",
           font=f_body, fill=(140, 140, 160))
    path = OUT / (uuid.uuid4().hex + ".png")
    img.save(str(path), "PNG")
    b64 = base64.b64encode(path.read_bytes()).decode()
    return "data:image/png;base64," + b64, str(path)
'''

# ---------------------------------------------------------------------------
# P5 — Prompt Methodologies as system-level response modes
# ---------------------------------------------------------------------------
FILES[r"core\prompts\__init__.py"] = ""

FILES[r"core\prompts\response_modes.json"] = r'''{
  "default": {
    "label": "Default",
    "system_addon": "Answer accurately, cite sources when applicable, admit uncertainty."
  },
  "genius": {
    "label": "Understand Anything Like a Genius",
    "system_addon": "Break the concept down using advanced analogies, real-world applications, counterexamples, and multiple perspectives. Then test the user's understanding with expert-level questions."
  },
  "skill_master": {
    "label": "Master Any Skill (Free Resources)",
    "system_addon": "Assume you are a master with 20+ years of experience. Reverse-engineer the path to mastery and produce a day-by-day plan using only free or low-cost resources."
  },
  "mental_blocks": {
    "label": "Fix Mental Blocks",
    "system_addon": "Analyze the issue like a cognitive scientist: root causes, behavioural patterns, then design a habit loop to eliminate it."
  },
  "clarity": {
    "label": "Turn Confusion into Clarity",
    "system_addon": "Explain step-by-step using metaphors, visual imagery, and real-world examples, then give a mental shortcut or framework to remember it forever."
  },
  "phd": {
    "label": "PhD-Level Breakdown",
    "system_addon": "Teach from first principles, cover foundational theories, historical evolution, and provide key papers and books for further study."
  },
  "mental_frameworks": {
    "label": "Build Mental Frameworks",
    "system_addon": "Construct a custom mental model or decision framework that simplifies how to approach, evaluate, and improve over time."
  },
  "brain_30d": {
    "label": "30-Day Brain Upgrade",
    "system_addon": "Design a practical 30-day program: high-IQ routines, mind-expanding prompts, advanced reading, memory techniques, and strategic rest."
  }
}
'''

FILES[r"core\prompts\modes.py"] = r'''import json, os

_P = os.path.join(os.path.dirname(__file__), "response_modes.json")
with open(_P, "r", encoding="utf-8") as f:
    MODES = json.load(f)

CURRENT = {"value": "default"}

def get_addon(mode=None):
    m = mode or CURRENT["value"]
    if m not in MODES:
        m = "default"
    return MODES[m]["system_addon"]

def list_modes():
    return [{"id": k, "label": v["label"]} for k, v in MODES.items()]

def set_mode(mode):
    if mode in MODES:
        CURRENT["value"] = mode
        return True
    return False

def get_mode():
    return CURRENT["value"]
'''

# ---------------------------------------------------------------------------
# P6 — Permission engine (lightweight, JSON policy)
# ---------------------------------------------------------------------------
FILES[r"governance\__init__.py"] = ""
FILES[r"governance\policies\__init__.py"] = ""

FILES[r"governance\permissions.py"] = r'''import os, json
from fastapi import Request, HTTPException

_POLICY_FILE = os.path.join(os.path.dirname(__file__), "policies", "policy.json")

DEFAULT_POLICY = {
  "roles": {
    "user":  ["/api/chat", "/api/learn/*", "/api/modes*", "/api/generate/*",
              "/api/convert", "/api/device/*", "/api/tools/*", "/api/logs/*"],
    "admin": ["/api/*"]
  },
  "level3_requires_approval": [
    "/api/tools/execute"
  ]
}

def _load():
    if not os.path.exists(_POLICY_FILE):
        os.makedirs(os.path.dirname(_POLICY_FILE), exist_ok=True)
        with open(_POLICY_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_POLICY, f, indent=2)
        return DEFAULT_POLICY
    with open(_POLICY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def _match(path, patterns):
    import fnmatch
    return any(fnmatch.fnmatch(path, p) for p in patterns)

def check(request: Request):
    role = request.headers.get("X-Role", "user")
    path = request.url.path
    if not path.startswith("/api/"):
        return
    policy = _load()
    allowed = policy.get("roles", {}).get(role, [])
    if not _match(path, allowed):
        raise HTTPException(status_code=403,
                            detail="Permission denied: " + role + " " + path)

PENDING_APPROVALS = {}

def request_approval(payload):
    import uuid
    rid = uuid.uuid4().hex
    PENDING_APPROVALS[rid] = {"payload": payload, "status": "pending"}
    return rid

def decide_approval(rid, decision):
    if rid not in PENDING_APPROVALS:
        return {"status": "unknown"}
    PENDING_APPROVALS[rid]["status"] = decision
    return PENDING_APPROVALS[rid]
'''

# ---------------------------------------------------------------------------
# P7 — Device registry (real hardware snapshot)
# ---------------------------------------------------------------------------
FILES[r"devices\__init__.py"] = ""

FILES[r"devices\registry.py"] = r'''import platform, socket, uuid, os
from datetime import datetime

_ID_FILE = os.path.join(os.path.dirname(__file__), "device_id.txt")

def _device_id():
    if os.path.exists(_ID_FILE):
        return open(_ID_FILE).read().strip()
    did = uuid.uuid4().hex
    with open(_ID_FILE, "w") as f:
        f.write(did)
    return did

def snapshot():
    info = {
        "id": _device_id(),
        "name": socket.gethostname(),
        "os": platform.system() + " " + platform.release(),
        "cpu": platform.processor() or platform.machine(),
        "python": platform.python_version(),
        "timestamp": datetime.utcnow().isoformat(),
    }
    try:
        import psutil
        info["cores"] = psutil.cpu_count(logical=True)
        info["cpu_percent"] = psutil.cpu_percent(interval=0.2)
        vm = psutil.virtual_memory()
        info["ram_total_gb"] = round(vm.total / (1024**3), 2)
        info["ram_used_gb"] = round(vm.used / (1024**3), 2)
        try:
            du = psutil.disk_usage("C:\\")
            info["disk_total_gb"] = round(du.total / (1024**3), 2)
            info["disk_free_gb"] = round(du.free / (1024**3), 2)
        except Exception:
            pass
    except ImportError:
        info["psutil"] = "not installed"
    return info
'''

# ---------------------------------------------------------------------------
# Writer
# ---------------------------------------------------------------------------
for rel, content in FILES.items():
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print("WROTE", p)

print()
print("DONE -", len(FILES), "files created/updated.")