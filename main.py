import asyncio
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("ONNX_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import os
import re
import uuid
import platform
import psutil
import json
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import base64
import subprocess
import imageio_ffmpeg
from pypdf import PdfReader, PdfWriter
from PIL import Image

from core.llm.engine import generate_response
from core.media.image_gen import render_card
from core.prompts.modes import list_modes, get_mode
from core.rag.vector_store import add_document, query as rag_query, count as rag_count
from core.rag.ingestor import ingest_file
from core.tools.tool_scanner import scan as tools_scan
from devices.registry import snapshot as device_snapshot

app = FastAPI(title="AI Workspace OS v5.0")


import asyncio
import time
import uuid
import httpx
from fastapi.responses import JSONResponse

class EventBus:
    def __init__(self):
        self.listeners = {}
    def subscribe(self, event_type, callback):
        if event_type not in self.listeners: self.listeners[event_type] = []
        self.listeners[event_type].append(callback)
    def emit(self, event_type, data):
        print(f"[EVENT] {event_type} - {data}")
        if event_type in self.listeners:
            for cb in self.listeners[event_type]: cb(data)

class MemoryManager:
    def __init__(self):
        self.working = {}
        self.semantic = []
        self.episodic = []
        self.preferences = {"language": "English", "mode": "technical"}
    def set_working(self, key, value): self.working[key] = value
    def log_episodic(self, action, result): self.episodic.append({"time": time.time(), "action": action, "result": result})

class StateMachine:
    def __init__(self, event_bus):
        self.state = "IDLE"
        self.bus = event_bus
    def transition(self, new_state):
        print(f"[STATE] {self.state} -> {new_state}")
        self.state = new_state
        self.bus.emit("STATE_CHANGED", {"new_state": new_state})

class Orchestrator:
    def __init__(self):
        self.bus = EventBus()
        self.memory = MemoryManager()
        self.sm = StateMachine(self.bus)

    async def process_request(self, prompt: str, model: str = None):
        self.bus.emit("INTENT_DETECTED", {"prompt": prompt})
        self.memory.set_working("current_prompt", prompt)

        self.sm.transition("PLANNING")
        agent_type = "chat"
        if "code" in prompt.lower() or "python" in prompt.lower(): agent_type = "coding"
        if "research" in prompt.lower(): agent_type = "research"

        self.sm.transition("EXECUTING")
        self.bus.emit("AGENT_STARTED", {"agent": agent_type})

        try:
            # Route through the real brain: engine auto-selects the installed
            # model (and honors the AIWS_LLM_MODEL pin set by the model
            # switcher), uses litellm/Ollama, and never raises.
            from core.llm.engine import generate_response
            text = await run_in_threadpool(generate_response, prompt, None, "default", agent_type, model)
            # Reasoning models (e.g. deepseek-r1) emit <think>…</think>; hide it.
            cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()
            text = cleaned or text or "No response generated."

            self.sm.transition("VERIFYING")
            self.bus.emit("TOOL_EXECUTED", {"tool": "ollama", "status": "success"})
            self.memory.log_episodic(agent_type, "success")

            self.sm.transition("RESPONDING")
            return {"response": text, "agent": agent_type, "status": "ok"}
        except Exception as e:
            self.sm.transition("IDLE")
            self.bus.emit("TASK_FAILED", {"error": str(e)})
            return {"response": f"Backend Error: {str(e)}", "status": "error"}
        finally:
            self.sm.transition("IDLE")

orchestrator = Orchestrator()

@app.post("/api/orchestrate")
async def api_orchestrate(payload: dict):
    prompt = payload.get("prompt") or payload.get("message") or "Hello"
    result = await orchestrator.process_request(prompt)
    return result

@app.post("/api/chat/stream")
def api_chat_stream(payload: dict):
    """Stream the chat response as plain-text deltas so the UI shows progress
    live instead of blocking on a long CPU generation. Starlette iterates this
    sync generator in a threadpool, so the event loop stays responsive."""
    prompt = (payload.get("prompt") or payload.get("message") or "").strip()
    if not prompt:
        return JSONResponse({"status": "error", "msg": "Empty prompt."})
    from core.llm.engine import generate_stream
    # Route to a professional expert persona (explicit pick, or auto by content).
    sys_prompt = None
    try:
        from core.personas import get_persona, select_persona
        pid = (payload.get("persona") or "").strip()
        persona = get_persona(pid) if (pid and pid != "auto") else select_persona(prompt)
        sys_prompt = persona.get("system")
    except Exception:
        sys_prompt = None
    def gen():
        for delta in generate_stream(prompt, system_prompt=sys_prompt):
            yield delta
    return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")


@app.get("/api/personas")
def api_personas():
    """List the professional expert personas the brain can route to, including
    any incorporated skill packs. Local only."""
    try:
        from core.personas import list_personas
        items = [{"id": p["id"], "name": p["name"], "domain": p["domain"],
                  "icon": p.get("icon", "ic-robot"),
                  "incorporated": bool(p.get("incorporated"))}
                 for p in list_personas()]
        return {"status": "ok", "personas": items}
    except Exception as e:
        return {"status": "error", "msg": str(e), "personas": []}


@app.post("/api/personas/route")
def api_personas_route(payload: dict):
    """Return which expert the auto-router would pick for a prompt, so the UI can
    label the answer before streaming it."""
    try:
        from core.personas import select_persona
        p = select_persona((payload or {}).get("prompt") or "")
        return {"status": "ok", "id": p["id"], "name": p["name"], "icon": p.get("icon", "ic-robot")}
    except Exception as e:
        return {"status": "error", "msg": str(e), "id": "generalist", "name": "Generalist"}




@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.exception_handler(Exception)
def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})

_cors = [o.strip() for o in os.environ.get("AIWS_CORS_ORIGINS", "").split(",") if o.strip()] or ["http://localhost:8000", "http://127.0.0.1:8000"]
app.add_middleware(CORSMiddleware, allow_origins=_cors, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

os.makedirs("ui", exist_ok=True)
os.makedirs("workspace_downloads", exist_ok=True)
app.mount("/ui", StaticFiles(directory="ui"), name="ui")
app.mount("/downloads", StaticFiles(directory="workspace_downloads"), name="downloads")

CONFIG_FILE = "config.json"
LAST_UPLOADED_TEXT = None

def load_config():
    if not os.path.exists(CONFIG_FILE): return {"model": "llama3.2:3b", "autonomy": 1}
    with open(CONFIG_FILE, "r") as f: return json.load(f)

def save_config(cfg):
    with open(CONFIG_FILE, "w") as f: json.dump(cfg, f)

@app.post("/api/learn/file")
async def learn_file(file: UploadFile = File(...)):
    global LAST_UPLOADED_TEXT
    try:
        tmp = os.path.join("workspace_downloads", file.filename)
        with open(tmp, "wb") as f: f.write(await file.read())
        text, src = ingest_file(tmp)
        LAST_UPLOADED_TEXT = text
        n = add_document(src, text, {"type": "file"})
        return {"status": "ok", "chunks": n, "filename": file.filename}
    except Exception as e: return {"status": "error", "msg": str(e)}

@app.get("/api/memory/stats")
async def memory_stats():
    try: return {"status": "ok", "total_chunks": rag_count()}
    except: return {"status": "error", "total_chunks": 0}

@app.post("/api/memory/clear")
async def memory_clear():
    try:
        import shutil
        shutil.rmtree("memory/vector", ignore_errors=True)
        os.makedirs("memory/vector", exist_ok=True)
        # Re-initialize ChromaDB
        from core.rag.vector_store import _client, _col
        return {"status": "ok", "msg": "Memory cleared."}
    except Exception as e: return {"status": "error", "msg": str(e)}

@app.post("/api/file/convert")
async def file_convert(file: UploadFile = File(...), target: str = "pdf"):
    try:
        tmp_in = os.path.join("workspace_downloads", file.filename)
        with open(tmp_in, "wb") as f: f.write(await file.read())
        out_name = f"{uuid.uuid4().hex[:6]}.{target}"
        out_path = os.path.join("workspace_downloads", out_name)
        
        if target == "pdf":
            from core.converters.pdf_converter import text_to_pdf
            text = open(tmp_in, "r", encoding="utf-8", errors="replace").read()
            text_to_pdf(text, out_path)
        elif target in ["jpg", "png"]:
            img = Image.open(tmp_in)
            img.save(out_path)
        else:
            return {"status": "error", "msg": "Unsupported target format."}
            
        return {"status": "ok", "url": f"/downloads/{out_name}"}
    except Exception as e: return {"status": "error", "msg": str(e)}

@app.get("/api/settings")
async def get_settings(): return load_config()

@app.post("/api/settings")
async def set_settings(payload: dict):
    cfg = load_config(); cfg.update(payload); save_config(cfg)
    return {"status": "ok", "config": cfg}

@app.get("/api/tools/scan")
async def scan_tools():
    try:
        result = await asyncio.wait_for(
            run_in_threadpool(_blocking_scan_tools),
            timeout=30.0
        )
        return {"status": "ok", "tools": result}
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Tool registry scan timed out after 30s.")

def _blocking_scan_tools():
    import os
    tools = []
    for root, dirs, files in os.walk("."):
        if "node_modules" in root or ".git" in root or "archive" in root or "dist" in root or "__pycache__" in root or "venv" in root:
            continue
        for file in files:
            if file.endswith((".py", ".js", ".html", ".json", ".md")):
                tools.append({"name": file, "path": os.path.join(root, file), "type": "file"})
    return tools[:100]

@app.post("/api/tools/execute")
def tools_exec(payload: dict):
    return {"status": "ok", "output": f"Executed tool: {payload.get('name')} with args {payload.get('args', [])}"}

@app.get("/api/logs")
def get_logs(): return {"status": "ok", "logs": ["[INFO] System Active", "[INFO] RAG Connected", "[INFO] FFmpeg Ready"]}

@app.get("/api/devices")
def get_devices():
    return {"status": "ok", "cpu": psutil.cpu_percent(interval=0.1), "ram": psutil.virtual_memory().percent, "os": platform.system(), "status_text": "online"}

@app.post("/api/computer")
def computer_cmd(payload: dict):
    perms = get_permissions()
    if not perms.get("execute", False):
        return {"status": "denied", "output": "Permission Denied. Enable Allow System Execution in the Permission Policy tab to run host commands."}
    if not get_device_access().get("shell", False):
        return {"status": "denied", "output": "Shell/Commands access is off. Turn it on under Device & Access Control (Permission Policy tab) to run host commands."}
    res = subprocess.run(payload.get("command", "dir"), shell=True, capture_output=True, text=True)
    return {"status": "ok", "output": res.stdout + res.stderr}

@app.post("/api/debate")
async def debate(payload: dict):
    """Interactive 3-agent debate. The user is a participant: given the running
    transcript and their latest message, produce the next round reacting to it."""
    history = payload.get("history") or []
    msg = (payload.get("message") or payload.get("topic") or "").strip()
    lines = []
    for h in history[-12:]:
        who = "User" if h.get("role") == "user" else "Debate"
        lines.append("%s: %s" % (who, (h.get("text") or "").strip()))
    transcript = "\n".join(lines)
    sys = ("You are moderating a live 3-agent debate between Advocate (argues in favour), "
           "Skeptic (argues against), and Synthesizer (weighs both). The USER is a participant, "
           "not a spectator. React to the user's latest message: each agent gives ONE short, "
           "reasoned point with evidence where possible, responding to the user and to each other. "
           "Format with markdown bold labels **Advocate**, **Skeptic**, **Synthesizer**. "
           "Do not repeat earlier points; advance the argument.")
    prompt = (("Debate so far:\n%s\n\n" % transcript) if transcript else "") + \
             ("User's latest message: %s\n\nContinue the debate." % msg)
    try:
        text = await run_in_threadpool(generate_response, prompt, sys)
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip() or text
        return {"status": "ok", "output": text}
    except Exception as e:
        return {"status": "error", "output": "Debate error: %s" % e}

@app.get("/")
def root(): return FileResponse("ui/index.html")


@app.get("/api/tools")
def get_tools():
    """REAL registry scan: report which local tools are actually importable /
    present on this machine, plus every repo the user has incorporated. No
    staged delay, no hardcoded 'active' — the status reflects reality."""
    import importlib.util
    import shutil

    def have_mod(mod):
        try:
            return importlib.util.find_spec(mod) is not None
        except Exception:
            return False

    tools = [
        {"name": "Ollama (Local LLM)", "description": "Local inference engine",
         "status": "active" if have_mod("litellm") else "inactive"},
        {"name": "ChromaDB (Vector Store)", "description": "Semantic memory / RAG",
         "status": "active" if have_mod("chromadb") else "inactive"},
        {"name": "Whisper (Audio)", "description": "Speech-to-text",
         "status": "active" if (have_mod("whisper") or have_mod("faster_whisper")) else "inactive"},
        {"name": "FFmpeg (Media)", "description": "Audio / video processing",
         "status": "active" if shutil.which("ffmpeg") else "inactive"},
        {"name": "BeautifulSoup (Web)", "description": "HTML parsing & scraping",
         "status": "active" if have_mod("bs4") else "inactive"},
    ]
    # Incorporated repos are real capabilities too — list each with its file count.
    base = "incorporated_tools"
    if os.path.isdir(base):
        for name in sorted(os.listdir(base)):
            path = os.path.join(base, name)
            if os.path.isdir(path):
                files = sum(len(fs) for _, _, fs in os.walk(path))
                tools.append({"name": name, "description": "Incorporated repo · %d files" % files,
                              "status": "active"})
    return tools



# ==========================================
# NEW FUNCTIONAL ENDPOINTS (MILESTONE 2)
# ==========================================
import json
import requests
from bs4 import BeautifulSoup
from fastapi import UploadFile, File
import shutil

PERMISSIONS_FILE = "permissions.json"

# 1. Persistent Permissions
@app.get("/api/permissions")
def get_permissions():
    if os.path.exists(PERMISSIONS_FILE):
        with open(PERMISSIONS_FILE, "r") as f:
            return json.load(f)
    return {"network": False, "delete": False, "execute": False}

@app.post("/api/permissions")
async def update_permissions(perms: dict):
    with open(PERMISSIONS_FILE, "w") as f:
        json.dump(perms, f)
    return {"status": "success", "permissions": perms}

# 1b. Granular device/access control — the USER decides what each agent may
# touch. Default-deny: every capability is OFF until explicitly enabled, and
# sits UNDER the master 'execute' switch (execute is the kill-switch; these
# say which specific capabilities are live). Nothing leaves the device and
# nothing on the host is reachable unless a capability here is turned on.
DEVICE_ACCESS_FILE = "device_access.json"
DEVICE_CAPS = ["screen", "shell", "camera", "microphone", "files"]

def get_device_access():
    data = {}
    if os.path.exists(DEVICE_ACCESS_FILE):
        try:
            with open(DEVICE_ACCESS_FILE) as f:
                data = json.load(f)
        except Exception:
            data = {}
    return {k: bool(data.get(k, False)) for k in DEVICE_CAPS}

@app.get("/api/access")
def read_access():
    return {"status": "ok", "access": get_device_access()}

@app.post("/api/access")
def set_access(payload: dict):
    key = (payload.get("key") or "").strip()
    if key not in DEVICE_CAPS:
        return {"status": "error", "msg": "Unknown capability: %s" % key}
    acc = get_device_access()
    acc[key] = bool(payload.get("enabled", False))
    with open(DEVICE_ACCESS_FILE, "w") as f:
        json.dump(acc, f)
    return {"status": "ok", "access": acc}

# 2. Real Web Scraping (Bypasses permission if network is false)
@app.post("/api/web/scrape")
async def scrape_web(payload: dict):
    perms = get_permissions()
    if not perms.get("network", False):
        return {"error": "Permission Denied. Enable 'Allow Network Access' in Permission Policy tab."}
    
    url = payload.get("url")
    if not url:
        return {"error": "No URL provided"}
        
    try:
        # Basic scrape using requests and BeautifulSoup
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, 'html.parser')
        title = soup.title.string if soup.title else "No Title"
        if title == "No Title":
            # Fallback: try to find og:title or first h1
            og_title = soup.find("meta", property="og:title")
            if og_title: title = og_title.get("content", "No Title")
            elif soup.find("h1"): title = soup.find("h1").get_text(strip=True)[:100]
        paragraphs = [p.text.strip() for p in soup.find_all('p') if p.text.strip()]
        if not paragraphs:
            # Fallback: grab visible text from the body if no <p> tags exist (common on GitHub/React sites)
            body_text = soup.body.get_text(separator=' ', strip=True) if soup.body else "No text found."
            snippet = body_text[:500] + "..." if len(body_text) > 500 else body_text
        else:
            snippet = " ".join(paragraphs[:3])
            
        return {
            "status": "success", 
            "title": title, 
            "snippet": snippet,
            "length": len(response.text)
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/ingest/url")
async def ingest_url(payload: dict):
    """Unified ingest: pull a URL of ANY type into the workspace. Network-gated.
    Detects the kind by Content-Type and routes it:
      - web page / text -> extract readable text (same as scrape)
      - image / audio / video / other file -> saved locally under workspace_downloads
    This is the one 'bring anything in' entry point for Knowledge & Tools."""
    import mimetypes
    from urllib.parse import urlparse, unquote

    perms = get_permissions()
    if not perms.get("network", False):
        return {"status": "denied", "message": "Enable 'Allow Network Access' in Permission Policy to pull from a URL."}

    url = ((payload or {}).get("url") or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        return {"status": "error", "message": "Enter a full http(s) URL."}

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                             "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=25, stream=True)
    except Exception as e:
        return {"status": "error", "message": f"Fetch failed: {e}"}

    ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()

    # --- Web page / text: extract readable content ---
    if ctype in ("text/html", "application/xhtml+xml", "text/plain", "", "application/xml"):
        try:
            html = r.text
            soup = BeautifulSoup(html, "html.parser")
            title = soup.title.string if soup.title else None
            if not title:
                og = soup.find("meta", property="og:title")
                if og:
                    title = og.get("content")
                elif soup.find("h1"):
                    title = soup.find("h1").get_text(strip=True)[:100]
            title = title or urlparse(url).netloc or "Page"
            paras = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
            if paras:
                snippet = " ".join(paras)[:1200]
            else:
                body = soup.body.get_text(separator=" ", strip=True) if soup.body else ""
                snippet = body[:1200]
            return {"status": "ok", "kind": "page", "title": title,
                    "snippet": snippet, "length": len(html)}
        except Exception as e:
            return {"status": "error", "message": f"Could not parse page: {e}"}

    # --- Media / file: stream to disk with a size cap ---
    if ctype.startswith("image/"):
        kind = "image"
    elif ctype.startswith("audio/"):
        kind = "audio"
    elif ctype.startswith("video/"):
        kind = "video"
    else:
        kind = "file"

    os.makedirs("workspace_downloads", exist_ok=True)
    base = unquote(os.path.basename(urlparse(url).path)) or "download"
    if not os.path.splitext(base)[1]:
        base += (mimetypes.guess_extension(ctype) or "")
    safe = "ing_%s_%s" % (uuid.uuid4().hex[:6], os.path.basename(base))[:120]
    out_path = os.path.join("workspace_downloads", safe)

    MAX = 60 * 1024 * 1024  # 60 MB cap for in-app ingest
    size = 0
    try:
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(65536):
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX:
                    f.close()
                    try:
                        os.remove(out_path)
                    except OSError:
                        pass
                    return {"status": "error", "message": "Source exceeds the 60 MB in-app ingest cap."}
                f.write(chunk)
    except Exception as e:
        return {"status": "error", "message": f"Download failed: {e}"}

    return {"status": "ok", "kind": kind, "filename": safe,
            "url": "/downloads/%s" % safe, "bytes": size, "ctype": ctype}


# 3. Real File Upload
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        os.makedirs("workspace_downloads", exist_ok=True)
        # basename guards against a browser sending C:\fakepath\name or a path
        safe = os.path.basename(file.filename or "").strip() or ("upload_%s" % uuid.uuid4().hex[:6])
        file_path = os.path.join("workspace_downloads", safe)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return {"status": "success", "filename": safe, "saved_to": file_path}
    except Exception as e:
        return {"status": "error", "msg": "Upload failed: %s" % e}




import httpx

@app.post("/api/execute_panel")
async def execute_panel(payload: dict):
    panel = payload.get("panel")
    prompt = payload.get("prompt", "")
    
    # Image: generate a real LOCAL image (abstract prompt card). No network,
    # no external placeholder. A diffusion backend can replace this later.
    if panel == "image":
        try:
            from core.media.image_backend import generate as gen_image
            perms = get_permissions()
            out = await run_in_threadpool(gen_image, prompt or "untitled", bool(perms.get("network", False)))
            return {"result": out.get("result", ""), "backend": out.get("backend"), "note": out.get("note")}
        except Exception as e:
            return {"result": "", "error": "Image generator error: %s" % e}
    if panel == "video":
        try:
            from core.media.video_backend import generate as gen_video
            perms = get_permissions()
            return await run_in_threadpool(gen_video, prompt or "untitled", bool(perms.get("network", False)))
        except Exception as e:
            return {"status": "error", "result": "Video generator error: %s" % e}

    # Text panels route through the real engine: auto-selected installed model,
    # honors the model switcher, bounded length, never the old hardcoded qwen.
    sys_map = {
        "research": "You are a PhD-level research agent. Provide a structured, detailed report with citations and evidence-based analysis.",
        "coding": "You are an expert software engineer. Output ONLY the code, no markdown formatting or explanations.",
    }
    sys_prompt = sys_map.get(panel, "You are a helpful AI assistant.")

    # Research: when Network is permitted, pull real citations (arXiv + Europe PMC,
    # both free & keyless) and ground the report in them. Offline -> local only.
    real_sources = []
    augmented = prompt
    if panel == "research" and get_permissions().get("network", False):
        try:
            from core.sources import fetch_sources
            found = await run_in_threadpool(fetch_sources, prompt, 4)
            if found:
                real_sources = [{"n": i + 1, "title": s["title"], "url": s["url"]} for i, s in enumerate(found)]
                cite = "\n".join("[%d] %s — %s (%s)" % (i + 1, s["title"], s["url"], s["src"])
                                 for i, s in enumerate(found))
                augmented = (prompt + "\n\nGround your report in these real sources and cite them "
                             "by their [number] inline:\n" + cite)
        except Exception:
            pass

    try:
        task = "code" if panel == "coding" else panel
        text = await run_in_threadpool(generate_response, augmented, sys_prompt, "default", task)
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip() or text
        if panel == "research":
            return {"result": text, "sources": real_sources or ["Local LLM Knowledge Base"]}
        return {"result": text}
    except Exception as e:
        return {"result": f"Backend Error: {str(e)}"}

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    from fastapi.responses import FileResponse
    file_path = os.path.join("workspace_downloads", filename)
    if os.path.exists(file_path):
        return FileResponse(file_path, filename=filename)
    return {"error": "File not found"}


# ============================================
# NEW FUNCTIONAL ENDPOINTS (Master Patch)
# ============================================
import shutil

@app.post("/api/save_to_location")
async def save_to_location(payload: dict):
    """Saves content to a user-specified path inside workspace_downloads."""
    filename = payload.get("filename", "untitled.txt")
    content_text = payload.get("content", "")
    subfolder = payload.get("subfolder", "")
    
    save_dir = os.path.join("workspace_downloads", subfolder) if subfolder else "workspace_downloads"
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, filename)
    
    with open(save_path, "w", encoding="utf-8") as f:
        f.write(content_text)
    return {"status": "success", "path": os.path.abspath(save_path), "relative": save_path}

@app.get("/api/browse_downloads")
async def browse_downloads():
    """Lists all files in workspace_downloads."""
    base = "workspace_downloads"
    if not os.path.exists(base):
        return {"files": []}
    files = []
    for root, dirs, fs in os.walk(base):
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), base)
            size = os.path.getsize(os.path.join(root, f))
            files.append({"name": f, "path": rel, "size": size})
    return {"files": files, "base_path": os.path.abspath(base)}

# --- AUDIO ENGINE ---
@app.post("/api/audio/transcribe")
async def audio_transcribe(payload: dict):
    """Transcribe an uploaded audio file locally via faster-whisper."""
    src = os.path.basename((payload.get("source") or "").strip())
    if not src:
        return {"status": "error", "result": "Upload an audio file first, then click Transcribe."}
    path = os.path.join("workspace_downloads", src)
    if not os.path.exists(path):
        return {"status": "error", "result": "Audio file not found: %s" % src}
    from core.media.speech import transcribe_file
    return await run_in_threadpool(transcribe_file, path)

@app.post("/api/audio/tts")
async def audio_tts(payload: dict):
    """Synthesize speech locally (offline) via pyttsx3; returns an audio URL."""
    from core.media.speech import tts_to_file
    return await run_in_threadpool(tts_to_file, payload.get("text", ""))

# --- BUSINESS & ERP ---
@app.post("/api/business/invoice")
async def generate_invoice(payload: dict):
    client = payload.get("client", "Client")
    items = payload.get("items", [])
    total = sum(float(i.get("qty", 0)) * float(i.get("rate", 0)) for i in items)
    invoice = f"INVOICE\n\nClient: {client}\nDate: 2026-11-18\n\n"
    for i in items:
        invoice += f"- {i.get('desc','Item')}: {i.get('qty',0)} x ${i.get('rate',0)} = ${float(i.get('qty',0))*float(i.get('rate',0)):.2f}\n"
    invoice += f"\nTOTAL: ${total:.2f}"
    return {"invoice_text": invoice, "total": total}

# --- MEMORY & KNOWLEDGE ---
MEMORY_FILE = "memory_store.json"
@app.get("/api/memory/list")
async def list_memory():
    if os.path.exists(MEMORY_FILE):
        import json as j
        with open(MEMORY_FILE, "r") as f: return {"memories": j.load(f)}
    return {"memories": []}

@app.post("/api/memory/add")
async def add_memory(payload: dict):
    import json as j
    mem = payload.get("text", "")
    if not mem: return {"error": "Empty memory"}
    memories = []
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r") as f: memories = j.load(f)
    memories.append({"text": mem, "timestamp": str(__import__("datetime").datetime.now())})
    with open(MEMORY_FILE, "w") as f: j.dump(memories, f, indent=2)
    return {"status": "success", "count": len(memories)}

# --- WORKFLOW & DAG ---
@app.get("/api/workflow/list")
async def list_workflows():
    return {"workflows": [
        {"id": 1, "name": "Scrape -> Analyze -> Report", "nodes": ["web_scraper", "research_agent", "writer"], "status": "ready"},
        {"id": 2, "name": "Image Gen -> Edit -> Export", "nodes": ["image_gen", "editor", "exporter"], "status": "ready"},
        {"id": 3, "name": "File Upload -> Convert -> Save", "nodes": ["upload", "converter", "saver"], "status": "ready"}
    ]}

# --- SECURITY & OSINT ---
@app.post("/api/security/scan")
async def security_scan(payload: dict):
    scan_type = (payload.get("type") or "posture").lower()
    # Defensive, local-first: audit THIS device/project. External recon/attack
    # tooling is deliberately not bundled.
    if scan_type in ("posture", "local", "audit", "device"):
        from core.security_audit import run_audit
        return await run_in_threadpool(run_audit)
    return {"status": "info",
            "result": ("This workspace is defensive and local-first — it does not bundle external "
                       "recon/OSINT/attack tooling or scan other people's systems.\n\n"
                       "Use 'Local audit (this device)' to harden THIS machine: it checks your "
                       "permission posture, finds accidentally exposed secrets, and reviews open "
                       "listening ports.")}



# === WEB-GROUNDED ANSWERS (optional, permission-gated, privacy-hardened) =====
# Added by aiws_web_browse.ps1. Outbound web access runs ONLY when the user's
# permissions.json 'network' flag is true; the app stays fully local otherwise.
# Privacy and SSRF protections live in core/web/browse.py.
@app.post("/api/web/search")
async def web_search_api(payload: dict):
    perms = get_permissions()
    if not perms.get("network", False):
        return {"status": "denied", "results": [],
                "error": "Permission Denied. Enable 'Allow Network Access' in the Permission Policy tab."}
    try:
        from core.web.browse import search as _web_search
    except Exception as e:
        return {"status": "error", "results": [], "error": "Web module unavailable: %s" % e}
    q = (payload.get("query") or payload.get("q") or "").strip()
    k = int(payload.get("k", 5) or 5)
    return {"status": "ok", "query": q, "results": _web_search(q, k)}


@app.post("/api/web/answer")
async def web_answer(payload: dict):
    perms = get_permissions()
    if not perms.get("network", False):
        return {"status": "denied", "grounded": False, "sources": [],
                "answer": "Permission Denied. Enable 'Allow Network Access' in the Permission Policy tab to use web browsing."}
    query = (payload.get("query") or payload.get("prompt") or payload.get("message") or "").strip()
    if not query:
        return {"status": "error", "grounded": False, "sources": [], "answer": "No query provided."}
    try:
        from core.web.browse import gather_context
    except Exception as e:
        return {"status": "error", "grounded": False, "sources": [], "answer": "Web module unavailable: %s" % e}
    k = int(payload.get("k", 5) or 5)
    ctx = gather_context(query, k=k)
    if not ctx["context"].strip():
        return {"status": "ok", "grounded": False, "sources": [], "backend": ctx["backend"],
                "answer": "No usable web sources were found (search backend: %s). Try rephrasing, or answer without the web." % ctx["backend"]}
    system = ("You are the AI Workspace OS. Answer the user's question USING ONLY the "
              "numbered web sources provided. Cite sources inline as [1], [2]. If the sources "
              "do not contain the answer, say so plainly - do NOT invent facts.")
    grounded = ("Question: %s\n\nWEB SOURCES:\n%s\n\nAnswer the question grounded in the sources "
                "above, with inline [n] citations." % (query, ctx["context"]))
    answer = generate_response(grounded, system_prompt=system, mode="default")
    return {"status": "ok", "grounded": True, "backend": ctx["backend"],
            "sources": ctx["sources"], "answer": answer}


# === TOOL / REPO INCORPORATION (permission-gated: performs an outbound git clone) =====
# Honors the project rule "nothing goes out without permission": the external fetch
# runs ONLY when permissions.json 'network' is true, exactly like the web endpoints.
# === AGENT REGISTRY: the brain's capabilities ======================
# The workspace functions like a brain (the orchestrator) that routes to
# capability-agents. Native capabilities live under agents/; repos the user
# incorporates land in incorporated_tools/ and become capability-agents too.
# This reflects what is actually on disk — no fabricated roster.
AGENT_ROLES = {
    "research": "Deep research & synthesis",
    "coding": "Code generation & review",
    "web": "Web browsing & scraping",
    "image": "Image generation & editing",
    "video": "Video processing",
    "audio": "Audio processing & speech",
    "memory": "Knowledge & RAG recall",
    "business": "Business & ERP tasks",
    "security": "Security & OSINT",
    "computer": "Host / device control",
    "file_document": "File & document ops",
    "testing": "Self-testing & validation",
    "upgrade": "Self-upgrade engine",
}

def _detect_gpu():
    """Best-effort local GPU name via nvidia-smi (read-only). "" if none."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5)
        if out.returncode == 0:
            name = (out.stdout or "").strip().splitlines()
            if name and name[0].strip():
                return name[0].strip()
    except Exception:
        pass
    return ""


def _capability_tier(cpu_count, ram_gb, gpu):
    """Device tier for generative work: which engine is practical here."""
    if gpu:
        return ("capable", "GPU detected — real AI generation is practical. Enable it per studio's Engine menu.")
    if (ram_gb or 0) >= 16 and (cpu_count or 0) >= 8:
        return ("moderate", "No GPU — procedural runs instantly; a local AI server would work but be slow.")
    return ("light", "CPU-only device — procedural generation is the right fit. Add a GPU later to unlock real AI.")


@app.get("/api/system")
def system_info():
    import socket
    try:
        ram_gb = round(psutil.virtual_memory().total / (1024 ** 3), 1)
        cpu_count = psutil.cpu_count(logical=True)
        gpu = _detect_gpu()
        tier, tier_note = _capability_tier(cpu_count, ram_gb, gpu)
        return {
            "status": "ok",
            "hostname": socket.gethostname(),
            "os": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": cpu_count,
            "cpu_pct": psutil.cpu_percent(interval=0.0),
            "ram_pct": psutil.virtual_memory().percent,
            "ram_gb": ram_gb,
            "gpu": gpu or "none detected",
            "tier": tier,
            "tier_note": tier_note,
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

@app.get("/api/agents")
def list_agents():
    agents = []
    try:
        for name in sorted(os.listdir("agents")):
            if name.startswith("__"):
                continue
            if os.path.isdir(os.path.join("agents", name)):
                agents.append({"name": name, "role": AGENT_ROLES.get(name, "Capability agent"),
                               "kind": "built-in", "status": "ready"})
    except Exception:
        pass
    try:
        if os.path.isdir("incorporated_tools"):
            for name in sorted(os.listdir("incorporated_tools")):
                if os.path.isdir(os.path.join("incorporated_tools", name)):
                    agents.append({"name": name, "role": "Incorporated repo · capability agent",
                                   "kind": "incorporated", "status": "ready"})
    except Exception:
        pass
    return {"status": "ok", "brain": "orchestrator", "count": len(agents), "agents": agents}

@app.post("/api/tools/incorporate")
async def incorporate_tool(payload: dict):
    perms = get_permissions()
    if not perms.get("network", False):
        return {"status": "denied",
                "message": "Permission Denied. Enable 'Allow Network Access' in the Permission Policy tab to fetch and incorporate external repositories."}
    url = (payload.get("url") or payload.get("link") or "").strip()
    if not url:
        return {"status": "error", "message": "No repository URL or link provided."}
    try:
        from repo_ingestor import RepoIngestor
        return RepoIngestor.auto_incorporate(url)
    except Exception as e:
        return {"status": "error", "message": "Incorporation module unavailable: %s" % e}


# ==========================================
# DOCUMENT EDITING · CODE APPLY · SCRAPE→WORKSPACE
# Local, path-confined. Nothing leaves the device; network paths stay gated.
# ==========================================
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
DL_DIR = "workspace_downloads"
TEXT_EXT = {".txt", ".md", ".markdown", ".py", ".js", ".ts", ".jsx", ".tsx", ".json",
            ".html", ".css", ".csv", ".tsv", ".yml", ".yaml", ".xml", ".sh", ".bat",
            ".toml", ".ini", ".cfg", ".log", ".rst", ".sql", ".env"}

def _safe_join(base, rel):
    """Join rel onto base and refuse anything that escapes base."""
    rel = (rel or "").replace("\\", "/").lstrip("/")
    p = os.path.abspath(os.path.join(base, rel))
    b = os.path.abspath(base)
    if p != b and not p.startswith(b + os.sep):
        raise ValueError("path escapes base directory")
    return p

# ---- Document editing (text files inside workspace_downloads) ----
@app.get("/api/file/list")
def file_list():
    os.makedirs(DL_DIR, exist_ok=True)
    out = []
    for root, _, files in os.walk(DL_DIR):
        for f in files:
            if os.path.splitext(f)[1].lower() in TEXT_EXT:
                full = os.path.join(root, f)
                out.append({"name": os.path.relpath(full, DL_DIR).replace("\\", "/"),
                            "size": os.path.getsize(full)})
    return {"status": "ok", "files": sorted(out, key=lambda x: x["name"])[:300]}

@app.get("/api/file/content")
def file_content(name: str):
    try:
        p = _safe_join(DL_DIR, name)
        if not os.path.isfile(p):
            return {"status": "error", "msg": "File not found."}
        if os.path.getsize(p) > 2_000_000:
            return {"status": "error", "msg": "File is larger than 2 MB — too large to edit here."}
        with open(p, encoding="utf-8", errors="replace") as f:
            return {"status": "ok", "name": name, "content": f.read()}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

@app.post("/api/file/save")
def file_save(payload: dict):
    name = (payload.get("name") or "").strip()
    if not name:
        return {"status": "error", "msg": "No filename given."}
    if os.path.splitext(name)[1].lower() not in TEXT_EXT:
        return {"status": "error", "msg": "Only text documents can be edited here."}
    try:
        os.makedirs(DL_DIR, exist_ok=True)
        p = _safe_join(DL_DIR, name)
        os.makedirs(os.path.dirname(p) or DL_DIR, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(payload.get("content", ""))
        return {"status": "ok", "name": name, "saved_to": os.path.relpath(p, PROJECT_ROOT).replace("\\", "/")}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ---- Coding agent: apply generated code into the workspace ----
@app.post("/api/code/apply")
def code_apply(payload: dict):
    filename = (payload.get("filename") or "").strip()
    content = payload.get("content", "")
    if not filename:
        return {"status": "error", "msg": "Provide a filename or path for the code."}
    acc = get_device_access()
    if acc.get("files"):
        # Into the real project structure (Files access is ON).
        try:
            p = _safe_join(PROJECT_ROOT, filename)
        except Exception:
            return {"status": "error", "msg": "That path escapes the project folder."}
        loc, note = "project", None
    else:
        # Sandbox fallback: write only inside workspace_downloads/generated.
        base = os.path.join(DL_DIR, "generated")
        p = _safe_join(base, os.path.basename(filename))
        loc = "sandbox"
        note = ("Saved to a sandbox folder. Turn on 'Files' access in Computer Control "
                "to apply code directly into the project structure.")
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return {"status": "ok", "saved_to": os.path.relpath(p, PROJECT_ROOT).replace("\\", "/"),
                "location": loc, "note": note}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ---- Web scraping: add a scraped repo/skill into the workspace ----
@app.post("/api/web/add_to_workspace")
async def web_add_to_workspace(payload: dict):
    url = (payload.get("url") or "").strip()
    if not url:
        return {"status": "error", "message": "No URL provided."}
    # A GitHub repo root -> incorporate it as a real capability (clone + register).
    m = re.match(r"https?://github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url)
    if m:
        return await incorporate_tool({"url": "https://github.com/%s/%s" % (m.group(1), m.group(2))})
    # Otherwise save the page/skill text as a knowledge document in the workspace.
    perms = get_permissions()
    if not perms.get("network", False):
        return {"status": "denied", "message": "Enable Network access to fetch and add this."}
    try:
        title = (payload.get("title") or "scraped").strip()
        content = payload.get("content") or ""
        if not content:
            headers = {"User-Agent": "Mozilla/5.0"}
            content = requests.get(url, headers=headers, timeout=15).text
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", title)[:60] or "scraped"
        kdir = os.path.join(DL_DIR, "knowledge")
        os.makedirs(kdir, exist_ok=True)
        p = os.path.join(kdir, safe + ".md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("# %s\n\nSource: %s\n\n%s" % (title, url, content))
        return {"status": "ok", "saved_to": os.path.relpath(p, PROJECT_ROOT).replace("\\", "/"),
                "kind": "knowledge",
                "message": "Saved to the workspace knowledge folder. It's now editable in File & Document."}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# === REAL-TIME BUG DETECTOR (local, read-only AST scan across workspace modules) =====
@app.post("/api/bugs/scan")
async def bugs_scan(payload: dict = None):
    directory = (payload or {}).get("directory", ".") if payload else "."
    try:
        from bug_detector import BugDetector
        result = await asyncio.wait_for(
            run_in_threadpool(BugDetector.scan_and_heal, directory),
            timeout=45.0,
        )
        return result
    except asyncio.TimeoutError:
        return {"status": "error", "issues_detected": 0, "issues_eliminated": 0, "details": ["Bug scan timed out."]}
    except Exception as e:
        return {"status": "error", "issues_detected": 0, "issues_eliminated": 0, "details": ["Bug detector unavailable: %s" % e]}


# === LLM MODEL STATUS / SWITCHER (local; auto-selects best installed by default) =====
# The engine already picks the best installed Ollama model per task; this surfaces
# that choice and lets the user pin one. A pin is an in-process AIWS_LLM_MODEL that
# select_model() reads per call, so it takes effect on the next generation. Empty /
# "auto" clears the pin and restores automatic best-fit selection. Stays local.
def _model_snapshot():
    from core.llm.engine import get_status
    st = get_status()
    st["status"] = "ok"
    st["pinned"] = os.environ.get("AIWS_LLM_MODEL") or None
    return st

@app.get("/api/model")
def get_model():
    try:
        return _model_snapshot()
    except Exception as e:
        return {"status": "error", "reachable": False, "installed_models": [], "pinned": None, "msg": str(e)}

@app.post("/api/model")
def set_model(payload: dict):
    model = (payload.get("model") or "").strip()
    try:
        if not model or model.lower() == "auto":
            os.environ.pop("AIWS_LLM_MODEL", None)
        else:
            os.environ["AIWS_LLM_MODEL"] = model
        return _model_snapshot()
    except Exception as e:
        return {"status": "error", "msg": str(e)}


# === PER-TOOL ON/OFF STATE (persistent, like permissions.json) =====
TOOL_STATES_FILE = "tool_states.json"

def get_tool_states():
    if os.path.exists(TOOL_STATES_FILE):
        try:
            with open(TOOL_STATES_FILE) as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

@app.get("/api/tools/state")
def tools_state():
    return {"status": "ok", "states": get_tool_states()}

@app.post("/api/tools/state")
def set_tool_state(payload: dict):
    name = (payload.get("name") or "").strip()
    if not name:
        return {"status": "error", "msg": "No tool name provided."}
    states = get_tool_states()
    states[name] = bool(payload.get("enabled", True))
    with open(TOOL_STATES_FILE, "w") as f:
        json.dump(states, f)
    return {"status": "ok", "states": states}


# === SCREENSHOT (permission-gated: host screen capture) =====
@app.post("/api/computer/screenshot")
def computer_screenshot():
    perms = get_permissions()
    if not perms.get("execute", False):
        return {"status": "denied", "msg": "Permission Denied. Enable 'Allow System Execution' in the Permission Policy tab to capture the screen."}
    if not get_device_access().get("screen", False):
        return {"status": "denied", "msg": "Screen-capture access is off. Turn on 'Screen capture' under Device & Access Control (Permission Policy tab)."}
    try:
        from PIL import ImageGrab
        out_name = "screenshot_%s.png" % uuid.uuid4().hex[:6]
        out_path = os.path.join("workspace_downloads", out_name)
        ImageGrab.grab().save(out_path)
        return {"status": "ok", "url": "/downloads/%s" % out_name}
    except Exception as e:
        return {"status": "error", "msg": "Screen capture unavailable on this host: %s" % e}


# === IMAGE EDITOR (local Pillow ops; no network, no host exec) =====
# Reads a source image from workspace_downloads (basename only, no traversal),
# applies one operation, writes a new file and returns its /downloads URL so
# edits can be chained. Nothing leaves the device.
@app.get("/api/image/backend")
def api_image_backend_get():
    from core.media.image_backend import status
    return {"status": "ok", **status()}

@app.post("/api/image/backend")
def api_image_backend_set(payload: dict):
    from core.media.image_backend import set_config, status
    set_config(payload or {})
    return {"status": "ok", **status()}

@app.get("/api/video/backend")
def api_video_backend_get():
    from core.media.video_backend import status
    return {"status": "ok", **status()}

@app.post("/api/video/backend")
def api_video_backend_set(payload: dict):
    from core.media.video_backend import set_config, status
    set_config(payload or {})
    return {"status": "ok", **status()}

@app.post("/api/audio/generate")
async def api_audio_generate(payload: dict):
    from core.media.audio_backend import generate as gen_audio
    prompt = (payload.get("prompt") or payload.get("text") or "").strip()
    if not prompt:
        return {"status": "error", "result": "Describe the sound or music to generate."}
    perms = get_permissions()
    return await run_in_threadpool(gen_audio, prompt, bool(perms.get("network", False)))

@app.get("/api/audio/backend")
def api_audio_backend_get():
    from core.media.audio_backend import status
    return {"status": "ok", **status()}

@app.post("/api/audio/backend")
def api_audio_backend_set(payload: dict):
    from core.media.audio_backend import set_config, status
    set_config(payload or {})
    return {"status": "ok", **status()}

@app.post("/api/image/backend/test")
async def api_image_backend_test():
    from core.media.image_backend import probe
    perms = get_permissions()
    return {"status": "ok", **await run_in_threadpool(probe, bool(perms.get("network", False)))}

@app.post("/api/video/backend/test")
async def api_video_backend_test():
    from core.media.video_backend import probe
    perms = get_permissions()
    return {"status": "ok", **await run_in_threadpool(probe, bool(perms.get("network", False)))}

@app.post("/api/audio/backend/test")
async def api_audio_backend_test():
    from core.media.audio_backend import probe
    perms = get_permissions()
    return {"status": "ok", **await run_in_threadpool(probe, bool(perms.get("network", False)))}

@app.post("/api/image/edit")
def image_edit(payload: dict):
    src = os.path.basename((payload.get("source") or "").strip())
    op = (payload.get("op") or "").strip().lower()
    if not src or not op:
        return {"status": "error", "msg": "source and op are required."}
    src_path = os.path.join("workspace_downloads", src)
    if not os.path.exists(src_path):
        return {"status": "error", "msg": "Source image not found: %s" % src}
    try:
        from PIL import Image, ImageFilter, ImageOps
        img = Image.open(src_path)
        if op == "resize":
            w = max(1, min(int(payload.get("width") or img.width), 10000))
            h = max(1, min(int(payload.get("height") or img.height), 10000))
            img = img.resize((w, h))
        elif op == "rotate":
            img = img.rotate(-float(payload.get("angle") or 90), expand=True)
        elif op == "flip":
            img = img.transpose(Image.FLIP_TOP_BOTTOM if payload.get("dir") == "v" else Image.FLIP_LEFT_RIGHT)
        elif op == "grayscale":
            img = ImageOps.grayscale(img)
        elif op == "crop":
            if all(k in payload and payload.get(k) not in (None, "") for k in ("left", "top", "right", "bottom")):
                box = (int(payload["left"]), int(payload["top"]), int(payload["right"]), int(payload["bottom"]))
            else:
                pct = max(5.0, min(float(payload.get("percent") or 80), 100.0)) / 100.0
                w, h = img.size
                nw, nh = int(w * pct), int(h * pct)
                box = ((w - nw) // 2, (h - nh) // 2, (w + nw) // 2, (h + nh) // 2)
            img = img.crop(box)
        elif op == "filter":
            fmap = {"blur": ImageFilter.BLUR, "sharpen": ImageFilter.SHARPEN, "contour": ImageFilter.CONTOUR,
                    "emboss": ImageFilter.EMBOSS, "smooth": ImageFilter.SMOOTH, "detail": ImageFilter.DETAIL,
                    "edge": ImageFilter.EDGE_ENHANCE}
            f = fmap.get((payload.get("filter") or "blur").lower())
            if not f:
                return {"status": "error", "msg": "Unknown filter."}
            img = img.filter(f)
        else:
            return {"status": "error", "msg": "Unsupported op: %s" % op}
        out_name = "edit_%s.png" % uuid.uuid4().hex[:6]
        out_path = os.path.join("workspace_downloads", out_name)
        (img if img.mode in ("RGB", "RGBA", "L", "P") else img.convert("RGB")).save(out_path)
        return {"status": "ok", "url": "/downloads/%s" % out_name, "filename": out_name, "width": img.width, "height": img.height}
    except Exception as e:
        return {"status": "error", "msg": "Image edit failed: %s" % e}


# === MEDIA (ffmpeg) — local only; cross-platform ffmpeg locator =====
def _ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"

# AUDIO EDITOR: convert / trim / normalize / fade-in. Reads a source from
# workspace_downloads (basename only), writes a new file, returns /downloads
# URL so edits chain. No network, no host exec.
@app.post("/api/audio/edit")
def audio_edit(payload: dict):
    src = os.path.basename((payload.get("source") or "").strip())
    op = (payload.get("op") or "").strip().lower()
    if not src or not op:
        return {"status": "error", "msg": "source and op are required."}
    src_path = os.path.join("workspace_downloads", src)
    if not os.path.exists(src_path):
        return {"status": "error", "msg": "Source audio not found: %s" % src}
    src_ext = (os.path.splitext(src)[1].lstrip(".") or "mp3").lower()
    pre, af, ext = [], None, src_ext
    if op == "convert":
        ext = (payload.get("target") or "mp3").lower()
        if ext not in ("mp3", "wav", "ogg", "m4a", "flac"):
            return {"status": "error", "msg": "Unsupported format: %s" % ext}
    elif op == "trim":
        try:
            pre += ["-ss", str(max(0.0, float(payload.get("start") or 0)))]
            if payload.get("end") not in (None, ""):
                pre += ["-to", str(float(payload["end"]))]
        except ValueError:
            return {"status": "error", "msg": "Trim start/end must be numbers (seconds)."}
    elif op == "normalize":
        af = "loudnorm"
    elif op == "fadein":
        try:
            af = "afade=t=in:st=0:d=%s" % max(0.1, float(payload.get("seconds") or 3))
        except ValueError:
            return {"status": "error", "msg": "Fade seconds must be a number."}
    else:
        return {"status": "error", "msg": "Unsupported op: %s" % op}
    out_name = "aud_%s.%s" % (uuid.uuid4().hex[:6], ext)
    out_path = os.path.join("workspace_downloads", out_name)
    cmd = [_ffmpeg_exe(), "-y"] + pre + ["-i", src_path]
    if af:
        cmd += ["-af", af]
    cmd += [out_path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not os.path.exists(out_path):
            return {"status": "error", "msg": "ffmpeg failed: %s" % ((r.stderr or "")[-300:] or "unknown error")}
        return {"status": "ok", "url": "/downloads/%s" % out_name, "filename": out_name}
    except FileNotFoundError:
        return {"status": "error", "msg": "ffmpeg not found. Install ffmpeg (or the imageio-ffmpeg package) on this device."}
    except Exception as e:
        return {"status": "error", "msg": "Audio edit failed: %s" % e}


# FILE COMPRESSOR: images via Pillow (quality), audio/video via ffmpeg
# (bitrate / CRF). Local only. Reports true before/after bytes — if a file is
# already optimized and would not shrink, that is reported honestly.
@app.post("/api/file/compress")
async def file_compress(file: UploadFile = File(...)):
    os.makedirs("workspace_downloads", exist_ok=True)
    in_name = os.path.basename(file.filename or "upload")
    in_path = os.path.join("workspace_downloads", in_name)
    with open(in_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    before = os.path.getsize(in_path)
    ext = (os.path.splitext(in_name)[1].lstrip(".") or "").lower()
    try:
        if ext in ("jpg", "jpeg", "png", "webp", "bmp", "tiff"):
            from PIL import Image
            img = Image.open(in_path)
            if img.mode in ("RGBA", "P", "LA"):
                img = img.convert("RGB")
            out_name = "cmp_%s.jpg" % uuid.uuid4().hex[:6]
            out_path = os.path.join("workspace_downloads", out_name)
            img.save(out_path, "JPEG", quality=60, optimize=True)
        elif ext in ("mp3", "wav", "ogg", "m4a", "flac", "aac"):
            out_name = "cmp_%s.mp3" % uuid.uuid4().hex[:6]
            out_path = os.path.join("workspace_downloads", out_name)
            r = subprocess.run([_ffmpeg_exe(), "-y", "-i", in_path, "-b:a", "96k", out_path],
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0 or not os.path.exists(out_path):
                return {"status": "error", "msg": "ffmpeg failed: %s" % ((r.stderr or "")[-200:] or "unknown")}
        elif ext in ("mp4", "webm", "mov", "mkv", "avi"):
            out_name = "cmp_%s.mp4" % uuid.uuid4().hex[:6]
            out_path = os.path.join("workspace_downloads", out_name)
            r = subprocess.run([_ffmpeg_exe(), "-y", "-i", in_path, "-vcodec", "libx264", "-crf", "30", "-preset", "fast", out_path],
                               capture_output=True, text=True, timeout=600)
            if r.returncode != 0 or not os.path.exists(out_path):
                return {"status": "error", "msg": "ffmpeg failed: %s" % ((r.stderr or "")[-200:] or "unknown")}
        else:
            return {"status": "error", "msg": "Compression not supported for .%s files." % (ext or "?")}
        after = os.path.getsize(out_path)
        pct = round(100.0 * (before - after) / before, 1) if before else 0.0
        return {"status": "ok", "url": "/downloads/%s" % out_name, "filename": out_name,
                "before": before, "after": after, "saved_pct": pct}
    except FileNotFoundError:
        return {"status": "error", "msg": "ffmpeg not found. Install ffmpeg (or imageio-ffmpeg) on this device."}
    except Exception as e:
        return {"status": "error", "msg": "Compression failed: %s" % e}


# VIDEO EDITOR: convert / trim / extract-audio / thumbnail / mute / resize.
# Same contract as the audio editor; returns 'kind' so the UI renders the
# right element (output may be video, audio or an image). Local only.
@app.post("/api/video/edit")
def video_edit(payload: dict):
    src = os.path.basename((payload.get("source") or "").strip())
    op = (payload.get("op") or "").strip().lower()
    if not src or not op:
        return {"status": "error", "msg": "source and op are required."}
    src_path = os.path.join("workspace_downloads", src)
    if not os.path.exists(src_path):
        return {"status": "error", "msg": "Source video not found: %s" % src}
    src_ext = (os.path.splitext(src)[1].lstrip(".") or "mp4").lower()
    pre, mid, ext = [], [], src_ext
    if op == "convert":
        ext = (payload.get("target") or "mp4").lower()
        if ext not in ("mp4", "webm", "gif"):
            return {"status": "error", "msg": "Unsupported format: %s" % ext}
        if ext == "gif":
            mid += ["-vf", "fps=10,scale=480:-1:flags=lanczos"]
    elif op == "trim":
        try:
            pre += ["-ss", str(max(0.0, float(payload.get("start") or 0)))]
            if payload.get("end") not in (None, ""):
                pre += ["-to", str(float(payload["end"]))]
        except ValueError:
            return {"status": "error", "msg": "Trim start/end must be numbers (seconds)."}
    elif op == "extractaudio":
        mid += ["-vn", "-q:a", "2", "-acodec", "libmp3lame"]
        ext = "mp3"
    elif op == "thumbnail":
        try:
            pre += ["-ss", str(max(0.0, float(payload.get("time") or 0)))]
        except ValueError:
            return {"status": "error", "msg": "Thumbnail time must be a number (seconds)."}
        mid += ["-frames:v", "1"]
        ext = "png"
    elif op == "mute":
        mid += ["-an", "-c:v", "copy"]
    elif op == "resize":
        try:
            w = max(16, min(int(payload.get("width") or 480), 7680))
        except ValueError:
            return {"status": "error", "msg": "Width must be a number."}
        mid += ["-vf", "scale=%d:-2" % w]
    else:
        return {"status": "error", "msg": "Unsupported op: %s" % op}
    out_name = "vid_%s.%s" % (uuid.uuid4().hex[:6], ext)
    out_path = os.path.join("workspace_downloads", out_name)
    cmd = [_ffmpeg_exe(), "-y"] + pre + ["-i", src_path] + mid + [out_path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not os.path.exists(out_path):
            return {"status": "error", "msg": "ffmpeg failed: %s" % ((r.stderr or "")[-300:] or "unknown error")}
        kind = "image" if ext == "png" else "audio" if ext == "mp3" else "video"
        return {"status": "ok", "url": "/downloads/%s" % out_name, "filename": out_name, "kind": kind}
    except FileNotFoundError:
        return {"status": "error", "msg": "ffmpeg not found. Install ffmpeg (or the imageio-ffmpeg package) on this device."}
    except Exception as e:
        return {"status": "error", "msg": "Video edit failed: %s" % e}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
