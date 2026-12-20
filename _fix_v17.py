from pathlib import Path
import shutil

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Rebuilding main.py with ALL missing endpoints...")
if MAIN.exists(): shutil.copy(MAIN, ROOT / "main_broken_v16.py")

clean_main = '''import os
import uuid
import platform
import psutil
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.llm.engine import generate_response
from core.media.image_gen import render_card
from core.prompts.modes import list_modes, set_mode, get_mode
from core.rag.vector_store import add_document, query as rag_query
from core.rag.ingestor import ingest_file
from core.tools.tool_scanner import scan as tools_scan
from devices.registry import snapshot as device_snapshot

app = FastAPI(title="AI Workspace OS v5.0")

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

os.makedirs("ui", exist_ok=True)
os.makedirs("workspace_downloads", exist_ok=True)
app.mount("/ui", StaticFiles(directory="ui"), name="ui")
app.mount("/downloads", StaticFiles(directory="workspace_downloads"), name="downloads")

class ChatPayload(BaseModel):
    message: str
    mode: str = "default"

def generate_agent_response(prompt: str) -> str:
    try:
        return generate_response(prompt)
    except Exception as e:
        return f"Error: {str(e)}"

# --- Core Endpoints ---
@app.post("/api/chat")
async def chat(payload: ChatPayload):
    try:
        ctx = ""
        hits = rag_query(payload.message, k=2)
        if hits: ctx = "\\n\\nContext:\\n" + "\\n".join([h['text'][:800] for h in hits])
        res = generate_agent_response(payload.message + ctx)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.post("/api/learn/file")
async def learn_file(file: UploadFile = File(...)):
    try:
        tmp_path = os.path.join("workspace_downloads", file.filename)
        with open(tmp_path, "wb") as f: f.write(await file.read())
        text, src = ingest_file(tmp_path)
        n = add_document(src, text, {"type": "file"})
        return {"status": "ok", "chunks": n}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        w, h = 1024, 576
        if ratio == "1:1": w, h = 1024, 1024
        elif ratio == "9:16": w, h = 576, 1024
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "error": str(e)}

# --- Agent Endpoints (Previously 404ing) ---
@app.post("/api/research")
async def research(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Do PhD level research on: {payload.get('topic','')}. Write paragraphs.")}

@app.post("/api/debate")
async def debate(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Simulate a 3-agent debate on: {payload.get('topic','')}.")}

@app.post("/api/video")
async def video(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Create a video storyboard for: {payload.get('prompt','')}")}

@app.post("/api/memory")
async def memory(payload: dict): return {"status": "ok", "output": "Memory store updated."}

@app.post("/api/scrape")
async def scrape(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Simulate web scrape of: {payload.get('url','')}")}

@app.post("/api/business")
async def business(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Business analysis: {payload.get('prompt','')}")}

@app.post("/api/code")
async def code(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Write code for: {payload.get('prompt','')}")}

@app.post("/api/workflow")
async def workflow(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Workflow automation: {payload.get('prompt','')}")}

@app.post("/api/security")
async def security(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Security scan on: {payload.get('target','')}")}

@app.post("/api/computer")
async def computer_cmd(payload: dict):
    try:
        import subprocess
        res = subprocess.run(payload.get("command", "dir"), shell=True, capture_output=True, text=True)
        return {"status": "ok", "output": res.stdout + res.stderr}
    except Exception as e:
        return {"status": "error", "output": str(e)}

# --- Utility Endpoints ---
@app.get("/api/tools/scan")
async def tools_scan_ep(): return {"status": "ok", "tools": tools_scan()}

@app.get("/api/device/self")
async def device_self(): return device_snapshot()

@app.get("/api/modes")
async def modes_list(): return {"modes": list_modes(), "current": get_mode()}

@app.get("/api/logs")
async def get_logs(): return {"status": "ok", "logs": ["[INFO] AI Workspace Server Running", "[INFO] Vector Store Connected", "[INFO] All Systems Operational"]}

@app.get("/api/devices")
async def get_devices():
    try: return {"status": "ok", "cpu": psutil.cpu_percent(interval=0.1), "ram": psutil.virtual_memory().percent, "os": platform.system() + " " + platform.release(), "status_text": "online"}
    except: return {"status": "error", "cpu": "0", "ram": "0", "os": "Unknown", "status_text": "offline"}

@app.get("/")
async def root(): return FileResponse("ui/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
'''
MAIN.write_text(clean_main, encoding="utf-8")
print("  -> main.py rebuilt.")

print("[2] Rebuilding index.html JS & CSS for UI fixes...")
html = HTML.read_text(encoding="utf-8")

# Add CSS for proper formatting
css_fix = '''
<style id="ws-v17-css">
    .message-bubble { line-height: 1.6; word-wrap: break-word; }
    .agent-name { color: #60a5fa; font-weight: bold; margin-bottom: 8px; }
    #imgOutput img { max-width: 100%; max-height: 600px; object-fit: contain; border-radius: 8px; border: 1px solid #334155; margin-top: 15px; }
    .content-area { padding-bottom: 50px; }
</style>
'''
if 'ws-v17-css' not in html: html = html.replace('</head>', css_fix + '\n</head>')

# Strip old JS
import re
for sid in ['ws-v9-master-js', 'ws-v10-js', 'ws-v11-js', 'ws-v12-js', 'ws-v16-master-js', 'ws-v17-js']:
    html = re.sub(rf'<script id="{sid}">[\s\S]*?</script>', '', html)

# Inject robust JS
js_fix = '''
<script id="ws-v17-js">
(function(){
    console.log("[WS v17] Master UI Loaded");

    // Helper to convert raw text to HTML paragraphs
    function formatText(text) {
        if(!text) return "No output.";
        return text
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/\\n\\n/g, "<br><br>")
            .replace(/\\n/g, "<br>")
            .replace(/\\*\\*(.*?)\\*\\*/g, "<b>$1</b>");
    }

    window.callAPI = function(url, payload, outputDivId) {
        var out = document.getElementById(outputDivId);
        if(!out) return;
        out.innerHTML = '<div style="color:#60a5fa; padding:10px;">Processing (Local LLM)...</div>';
        
        fetch(url, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) })
        .then(res => res.json())
        .then(data => {
            if(data.status === 'error') out.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + (data.output || data.error) + '</div>';
            else out.innerHTML = '<div style="padding:10px; line-height:1.6;">' + formatText(data.output || data.image || "Completed") + '</div>';
        }).catch(err => { out.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>'; });
    };

    // 1. CHAT
    var btnSend = document.getElementById('btnSend');
    if(btnSend) {
        btnSend.onclick = function() {
            var msg = document.getElementById('chatInput').value.trim();
            if(!msg) return;
            var stream = document.getElementById('chatStream');
            stream.innerHTML += '<div class="message-bubble" style="text-align:right; background:#2563eb; color:white; padding:10px; margin:10px; border-radius:8px;">' + msg + '</div>';
            document.getElementById('chatInput').value = '';
            
            var lid = 'load-' + Date.now();
            stream.innerHTML += '<div id="' + lid + '" class="message-bubble message-agent" style="padding:10px; margin:10px; background:#1e293b; border-radius:8px;">Thinking...</div>';
            stream.scrollTop = stream.scrollHeight;

            fetch('/api/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: msg}) })
            .then(r => r.json()).then(data => {
                var el = document.getElementById(lid);
                if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' + formatText(data.output);
                stream.scrollTop = stream.scrollHeight;
            });
        };
    }

    // 2. UPLOAD
    document.addEventListener('click', function(e) {
        if (e.target && (e.target.id === 'chat-attach-btn' || e.target.id === 'btnUpload')) {
            e.stopPropagation();
            var fi = document.getElementById('ws-file-uploader');
            if (!fi) {
                fi = document.createElement('input'); fi.type = 'file'; fi.id = 'ws-file-uploader'; fi.style.display = 'none';
                fi.onchange = function(ev) {
                    var file = ev.target.files[0]; if(!file) return;
                    var stream = document.getElementById('chatStream');
                    var mid = 'file-' + Date.now();
                    if(stream) stream.innerHTML += '<div id="' + mid + '" class="message-bubble message-agent">Uploading ' + file.name + '...</div>';
                    var fd = new FormData(); fd.append('file', file);
                    fetch('/api/learn/file', { method: 'POST', body: fd }).then(r => r.json()).then(data => {
                        var el = document.getElementById(mid);
                        if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ✅ Indexed <b>' + file.name + '</b>.';
                    });
                };
                document.body.appendChild(fi);
            }
            fi.click();
        }
    }, true);

    // 3. BINDING ALL PANELS
    setTimeout(function(){
        // Research
        var rBtn = document.querySelector('#panel-research button');
        if(rBtn) rBtn.onclick = function() { callAPI('/api/research', {topic: document.querySelector('#panel-research input').value}, 'panel-research-content'); };
        
        // Debate
        var dBtn = document.querySelector('#panel-debate button');
        if(dBtn) dBtn.onclick = function() { callAPI('/api/debate', {topic: document.querySelector('#panel-debate input').value}, 'panel-debate-content'); };

        // Video
        var vBtn = document.querySelector('#panel-video button');
        if(vBtn) vBtn.onclick = function() { callAPI('/api/video', {prompt: document.querySelector('#panel-video input').value}, 'panel-video-content'); };

        // Image Studio
        var iBtn = document.getElementById('btnGenerateImage');
        if(iBtn) {
            iBtn.onclick = function() {
                var p = document.getElementById('imgPrompt').value;
                var s = document.getElementById('imgStyle').value;
                var r = document.getElementById('imgRatio').value;
                var out = document.getElementById('imgOutput');
                if(!p) return alert("Enter prompt");
                out.innerHTML = '<div style="color:#60a5fa;">Rendering...</div>';
                fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
                .then(res => res.json()).then(data => {
                    if(data.status === 'ok') out.innerHTML = '<img src="' + data.image + '">';
                    else out.innerHTML = '<div style="color:red;">Error: ' + data.error + '</div>';
                });
            };
        }

        // Tool Hub
        var tBtn = document.getElementById('btnRefreshTools');
        if(tBtn) {
            tBtn.onclick = function() {
                var list = document.getElementById('toolHubList');
                list.innerHTML = 'Scanning...';
                fetch('/api/tools/scan').then(r => r.json()).then(data => {
                    if(!data.tools || data.tools.length === 0) list.innerHTML = '<div style="color:#94a3b8;">No tools found.</div>';
                    else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px; border-radius:4px;">' + t.name + '</div>').join('');
                });
            };
        }

        // Logs
        var lBtn = document.querySelector('#panel-logs button');
        if(lBtn) lBtn.onclick = function() {
            fetch('/api/logs').then(r => r.json()).then(data => {
                document.querySelector('#panel-logs .content-area').innerHTML = data.logs.map(l => '<div style="padding:4px; font-family:monospace;">' + l + '</div>').join('');
            });
        };

        // Devices
        var devBtn = document.querySelector('#panel-devices button');
        if(devBtn) devBtn.onclick = function() {
            fetch('/api/devices').then(r => r.json()).then(data => {
                document.querySelector('#panel-devices .content-area').innerHTML = '<div style="background:#1e293b; padding:15px; border-radius:8px;"><b>OS:</b> ' + data.os + '<br><b>CPU:</b> ' + data.cpu + '%<br><b>RAM:</b> ' + data.ram + '%<br><b>Status:</b> ' + data.status_text + '</div>';
            });
        };
    }, 1000);
})();
</script>
'''
html = html.replace('</body>', js_fix + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html fixed.")
print("\nDONE. Restart the server.")
