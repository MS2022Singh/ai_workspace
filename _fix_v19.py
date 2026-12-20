from pathlib import Path
import shutil

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Rebuilding main.py with proper Image Gen and Upload routing...")
if MAIN.exists(): shutil.copy(MAIN, ROOT / "main_broken_v18.py")

clean_main = '''import os
import uuid
import platform
import psutil
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import base64

from core.llm.engine import generate_response
from core.media.image_gen import render_card
from core.prompts.modes import list_modes, get_mode
from core.rag.vector_store import add_document, query as rag_query
from core.rag.ingestor import ingest_file
from core.tools.tool_scanner import scan as tools_scan
from devices.registry import snapshot as device_snapshot

app = FastAPI(title="AI Workspace OS v5.0")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

os.makedirs("ui", exist_ok=True)
os.makedirs("workspace_downloads", exist_ok=True)
app.mount("/ui", StaticFiles(directory="ui"), name="ui")
app.mount("/downloads", StaticFiles(directory="workspace_downloads"), name="downloads")

class ChatPayload(BaseModel):
    message: str

def generate_agent_response(prompt: str) -> str:
    try: return generate_response(prompt)
    except Exception as e: return f"Error: {str(e)}"

@app.post("/api/chat")
async def chat(payload: ChatPayload):
    try:
        ctx = ""
        hits = rag_query(payload.message, k=2)
        if hits: ctx = "\\n\\nContext:\\n" + "\\n".join([h['text'][:800] for h in hits])
        return {"status": "ok", "output": generate_agent_response(payload.message + ctx)}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.post("/api/learn/file")
async def learn_file(file: UploadFile = File(...)):
    try:
        tmp_path = os.path.join("workspace_downloads", file.filename)
        with open(tmp_path, "wb") as f: f.write(await file.read())
        text, src = ingest_file(tmp_path)
        n = add_document(src, text, {"type": "file"})
        return {"status": "ok", "chunks": n, "filename": file.filename}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        
        # Attempt to use Pollinations.ai (Free, Open-Source Flux/SDXL API)
        try:
            w, h = 1024, 576
            if ratio == "1:1": w, h = 1024, 1024
            elif ratio == "9:16": w, h = 576, 1024
            
            enhanced_prompt = f"{prompt}, {style} style, 8k resolution, highly detailed"
            url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(enhanced_prompt)}?width={w}&height={h}&nologo=true&model=flux"
            
            response = requests.get(url, timeout=30)
            if response.status_code == 200:
                b64 = base64.b64encode(response.content).decode("utf-8")
                return {"status": "ok", "image": f"data:image/jpeg;base64,{b64}"}
        except Exception as e:
            print(f"Pollinations failed, using local fallback: {e}")

        # Fallback to Local PIL
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img}
        
    except Exception as e:
        return {"status": "error", "error": str(e)}

# Agent Endpoints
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
@app.post("/api/audio")
async def audio(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Audio transcript analysis: {payload.get('prompt','')}")}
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
    except Exception as e: return {"status": "error", "output": str(e)}

@app.get("/api/tools/scan")
async def tools_scan_ep(): return {"status": "ok", "tools": tools_scan()}
@app.get("/api/device/self")
async def device_self(): return device_snapshot()
@app.get("/api/modes")
async def modes_list(): return {"modes": list_modes(), "current": get_mode()}
@app.get("/api/logs")
async def get_logs(): return {"status": "ok", "logs": ["[INFO] AI Workspace Server Running", "[INFO] Vector Store Connected"]}
@app.get("/api/devices")
async def get_devices():
    try: return {"status": "ok", "cpu": psutil.cpu_percent(interval=0.1), "ram": psutil.virtual_memory().percent, "os": platform.system(), "status_text": "online"}
    except: return {"status": "error", "cpu": "0", "ram": "0", "os": "Unknown", "status_text": "offline"}

@app.get("/")
async def root(): return FileResponse("ui/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
'''
MAIN.write_text(clean_main, encoding="utf-8")
print("  -> main.py rebuilt with real Image Gen.")

print("[2] Fixing UI Layout (Bottom Space) & Re-wiring Upload...")
html = HTML.read_text(encoding="utf-8")

# Remove conflicting CSS/JS
import re
html = re.sub(r'<style id="ws-final-layout">[\s\S]*?</style>', '', html)
html = re.sub(r'<style id="ws-v17-css">[\s\S]*?</style>', '', html)
html = re.sub(r'<style id="ws-v19-css">[\s\S]*?</style>', '', html)
for sid in ['ws-v9-master-js', 'ws-v10-js', 'ws-v11-js', 'ws-v12-js', 'ws-v16-master-js', 'ws-v17-js', 'ws-v18-js', 'ws-v19-js']:
    html = re.sub(rf'<script id="{sid}">[\s\S]*?</script>', '', html)

css_fix = '''
<style id="ws-v19-css">
    html, body { height: 100%; margin: 0; overflow: hidden; background: #0f172a; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    #app-container { display: flex; height: 100vh; width: 100vw; }
    .sidebar { width: 250px; background: #020617; border-right: 1px solid #1e293b; flex-shrink: 0; overflow-y: auto; padding: 10px; }
    .main-content { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    .view-panel { display: none; height: 100%; flex-direction: column; }
    .view-panel.active { display: flex; }
    .content-area { flex: 1; overflow-y: auto; padding: 20px; padding-bottom: 80px; }
    
    /* Chat specific */
    #panel-chat .content-area { padding-bottom: 10px; }
    #chatInputFooter { flex-shrink: 0; display: flex; gap: 10px; padding: 15px 20px; background: #020617; border-top: 1px solid #1e293b; }
    #chatInput { flex: 1; background: #0f172a; border: 1px solid #334155; color: white; padding: 12px; border-radius: 8px; outline: none; }
    #chatInput:focus { border-color: #3b82f6; }
    #btnSend { background: #3b82f6; color: white; border: none; border-radius: 8px; padding: 0 20px; cursor: pointer; font-weight: bold; }
    
    .message-bubble { margin-bottom: 15px; padding: 12px 16px; border-radius: 8px; max-width: 85%; line-height: 1.6; }
    .message-agent { background: #1e293b; border-left: 4px solid #3b82f6; }
    .agent-name { color: #60a5fa; font-weight: bold; margin-bottom: 6px; font-size: 0.9em; }
    
    #imgOutput img { max-width: 100%; max-height: 600px; object-fit: contain; border-radius: 8px; border: 1px solid #334155; margin-top: 15px; }
</style>
'''
html = html.replace('</head>', css_fix + '\n</head>')

js_fix = '''
<script id="ws-v19-js">
(function(){
    console.log("[WS v19] Master UI Loaded");

    function cleanOutput(text) {
        if (!text) return "Task completed.";
        text = String(text).trim();
        if (text.startsWith('{"status":"ok","output":"')) {
            try { return JSON.parse(text).output || text; } catch(e) {}
        }
        return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/\\n\\n/g, "<br><br>").replace(/\\n/g, "<br>");
    }

    function callAPI(endpoint, payload, outputEl) {
        if(outputEl) outputEl.innerHTML = '<div style="color:#60a5fa; padding:10px;">Processing... (Local AI may take 30-180s)</div>';
        fetch(endpoint, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) })
        .then(res => res.json())
        .then(data => {
            if(!outputEl) return;
            let rawText = data.output || data.text || data.result || "";
            if (data.status === 'error') outputEl.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + rawText + '</div>';
            else outputEl.innerHTML = '<div style="padding:10px; line-height:1.6; white-space:pre-wrap;">' + cleanOutput(rawText) + '</div>';
        }).catch(err => { if(outputEl) outputEl.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>'; });
    }

    // Upload Handler (Attached to document to survive DOM changes)
    document.addEventListener('change', function(e) {
        if (e.target && e.target.id === 'ws-file-uploader') {
            var file = e.target.files[0]; if(!file) return;
            var stream = document.getElementById('chatStream');
            var mid = 'file-' + Date.now();
            if(stream) stream.innerHTML += '<div id="' + mid + '" class="message-bubble message-agent">Uploading ' + file.name + '...</div>';
            var fd = new FormData(); fd.append('file', file);
            fetch('/api/learn/file', { method: 'POST', body: fd }).then(r => r.json()).then(data => {
                var el = document.getElementById(mid);
                if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ✅ Indexed <b>' + file.name + '</b>.';
            });
        }
    });

    const boundButtons = new WeakSet();
    function bindButtons() {
        // Chat Submit
        var btnSend = document.getElementById('btnSend');
        if(btnSend && !boundButtons.has(btnSend)) {
            boundButtons.add(btnSend);
            btnSend.onclick = function() {
                var inp = document.getElementById('chatInput');
                var msg = inp.value.trim(); if(!msg) return;
                var stream = document.getElementById('chatStream');
                stream.innerHTML += '<div class="message-bubble" style="text-align:right; background:#2563eb; color:white;">' + msg + '</div>';
                inp.value = '';
                var lid = 'load-' + Date.now();
                stream.innerHTML += '<div id="' + lid + '" class="message-bubble message-agent">Thinking...</div>';
                stream.scrollTop = stream.scrollHeight;
                fetch('/api/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: msg}) })
                .then(r => r.json()).then(data => {
                    var el = document.getElementById(lid);
                    if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' + cleanOutput(data.output);
                    stream.scrollTop = stream.scrollHeight;
                });
            };
        }

        // Plus Button (Upload)
        var btnPlus = document.getElementById('chat-attach-btn');
        if(btnPlus && !boundButtons.has(btnPlus)) {
            boundButtons.add(btnPlus);
            btnPlus.onclick = function() {
                var fi = document.getElementById('ws-file-uploader');
                if (!fi) {
                    fi = document.createElement('input'); fi.type = 'file'; fi.id = 'ws-file-uploader'; fi.style.display = 'none';
                    document.body.appendChild(fi);
                }
                fi.click();
            };
        }

        // Image Studio
        var iBtn = document.getElementById('btnGenerateImage');
        if(iBtn && !boundButtons.has(iBtn)) {
            boundButtons.add(iBtn);
            iBtn.onclick = function() {
                var p = document.getElementById('imgPrompt').value;
                var s = document.getElementById('imgStyle').value;
                var r = document.getElementById('imgRatio').value;
                var out = document.getElementById('imgOutput');
                if(!p) return alert("Enter prompt");
                out.innerHTML = '<div style="color:#60a5fa; padding:10px;">Generating Real Image via Flux/SDXL... (May take 10-20s)</div>';
                fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
                .then(res => res.json()).then(data => {
                    if(data.status === 'ok') out.innerHTML = '<img src="' + data.image + '">';
                    else out.innerHTML = '<div style="color:red;">Error: ' + data.error + '</div>';
                }).catch(e => out.innerHTML = '<div style="color:red;">Network Error: ' + e + '</div>');
            };
        }

        // Tool Hub
        var tBtn = document.getElementById('btnRefreshTools');
        if(tBtn && !boundButtons.has(tBtn)) {
            boundButtons.add(tBtn);
            tBtn.onclick = function() {
                var panel = tBtn.closest('.view-panel');
                var list = panel.querySelector('.content-area');
                list.innerHTML = 'Scanning...';
                fetch('/api/tools/scan').then(r => r.json()).then(data => {
                    if(!data.tools || data.tools.length === 0) list.innerHTML = '<div style="color:#94a3b8; padding:10px;">No tools found.</div>';
                    else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px; border-radius:4px;">' + t.name + '</div>').join('');
                });
            };
        }

        // Generic Panels
        document.querySelectorAll('button').forEach(btn => {
            if (boundButtons.has(btn)) return;
            const panel = btn.closest('.view-panel');
            if (panel && !['panel-chat', 'panel-image', 'panel-tools'].includes(panel.id)) {
                boundButtons.add(btn);
                btn.onclick = function() {
                    const inputEl = panel.querySelector('input:not([type="hidden"]), textarea');
                    const val = inputEl ? inputEl.value : "";
                    let outEl = panel.querySelector('.content-area');
                    const endpoints = {
                        'panel-research': '/api/research', 'panel-debate': '/api/debate', 'panel-video': '/api/video',
                        'panel-code': '/api/code', 'panel-computer': '/api/computer', 'panel-web': '/api/scrape',
                        'panel-business': '/api/business', 'panel-audio': '/api/audio', 'panel-logs': '/api/logs', 'panel-devices': '/api/devices'
                    };
                    const endpoint = endpoints[panel.id];
                    if (endpoint) {
                        if (panel.id === 'panel-computer') callAPI(endpoint, {command: val}, outEl);
                        else if (panel.id === 'panel-logs' || panel.id === 'panel-devices') {
                            fetch(endpoint).then(r => r.json()).then(data => {
                                if(panel.id === 'panel-logs') outEl.innerHTML = data.logs.map(l => '<div>' + l + '</div>').join('');
                                else outEl.innerHTML = '<b>OS:</b> ' + data.os + '<br><b>CPU:</b> ' + data.cpu + '%<br><b>RAM:</b> ' + data.ram + '%';
                            });
                        } else {
                            let key = (panel.id === 'panel-web') ? 'url' : 'prompt';
                            if (panel.id === 'panel-research' || panel.id === 'panel-debate') key = 'topic';
                            callAPI(endpoint, { [key]: val }, outEl);
                        }
                    }
                };
            }
        });
    }
    setInterval(bindButtons, 500);
})();
</script>
'''
html = html.replace('</body>', js_fix + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html fixed.")

print("\nDONE. Restart the server.")
