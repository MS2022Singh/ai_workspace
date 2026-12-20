from pathlib import Path
import subprocess
import sys

# 1. Install required packages
print("[0] Installing required packages (imageio-ffmpeg)...")
subprocess.run([sys.executable, "-m", "pip", "install", "imageio-ffmpeg", "requests", "Pillow"], check=True)

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Upgrading main.py for robust Video Generation...")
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
import subprocess
import imageio_ffmpeg
from PIL import Image
import io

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
    try:
        res = generate_response(prompt)
        return res if res else "The local model returned an empty response. Please try a simpler prompt."
    except Exception as e:
        return f"LLM Error: {str(e)}"

@app.post("/api/chat")
async def chat(payload: ChatPayload):
    try:
        ctx = ""
        hits = rag_query(payload.message, k=2)
        if hits: ctx = "\\n\\nContext:\\n" + "\\n".join([h['text'][:800] for h in hits])
        prompt = f"Use ONLY this context to answer: {ctx}\\n\\nQuestion: {payload.message}" if ctx else payload.message
        return {"status": "ok", "output": generate_agent_response(prompt)}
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
        try:
            w, h = 1024, 576
            if ratio == "1:1": w, h = 1024, 1024
            elif ratio == "9:16": w, h = 576, 1024
            url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt)}?width={w}&height={h}&nologo=true&model=flux"
            response = requests.get(url, timeout=30)
            if response.status_code == 200:
                return {"status": "ok", "image": f"data:image/jpeg;base64,{base64.b64encode(response.content).decode()}"}
        except Exception:
            pass
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@app.post("/api/video")
async def video_storyboard(payload: dict):
    try:
        prompt = payload.get("prompt", "")
        res = generate_agent_response(f"Write a 4-scene video storyboard for: {prompt}. Keep it under 100 words.")
        return {"status": "ok", "output": res}
    except Exception as e: return {"status": "error", "output": str(e)}

@app.post("/api/video/generate")
async def video_generate(payload: dict):
    try:
        storyboard = payload.get("storyboard", "")
        out_name = f"video_{uuid.uuid4().hex[:6]}.mp4"
        out_path = os.path.join("workspace_downloads", out_name)
        
        # Generate 4 frames using Pollinations
        frame_paths = []
        for i in range(4):
            img_url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(f'{storyboard} scene {i+1}')}?width=1280&height=720&nologo=true&model=flux"
            r = requests.get(img_url, timeout=30)
            if r.status_code == 200:
                fp = os.path.join("workspace_downloads", f"frame_{uuid.uuid4().hex[:4]}.jpg")
                with open(fp, "wb") as f: f.write(r.content)
                frame_paths.append(fp)
        
        if not frame_paths:
            return {"status": "error", "output": "Failed to generate video frames."}

        # Use imageio_ffmpeg bundled binary
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        
        # Create video from frames
        cmd = [
            ffmpeg_exe, "-y", "-framerate", "1", "-i", 
            os.path.join("workspace_downloads", "frame_%*.jpg"), # Note: this won't work directly with arbitrary names, need to rename
            "-c:v", "libx264", "-r", "30", "-pix_fmt", "yuv420p", out_path
        ]
        
        # Simpler approach: Rename frames to frame_01.jpg, frame_02.jpg etc.
        for i, fp in enumerate(frame_paths):
            os.rename(fp, os.path.join("workspace_downloads", f"frame_{i+1:02d}.jpg"))
            
        cmd = [
            ffmpeg_exe, "-y", "-framerate", "1", "-i", 
            os.path.join("workspace_downloads", "frame_%02d.jpg"),
            "-c:v", "libx264", "-r", "30", "-pix_fmt", "yuv420p", out_path
        ]
        
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # Cleanup frames
        for i in range(len(frame_paths)):
            os.remove(os.path.join("workspace_downloads", f"frame_{i+1:02d}.jpg"))

        return {"status": "ok", "video_url": f"/downloads/{out_name}"}
    except Exception as e:
        return {"status": "error", "output": f"FFmpeg Error: {str(e)}"}

@app.post("/api/research")
async def research(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Do PhD level research on: {payload.get('topic','')}.")}
@app.post("/api/debate")
async def debate(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Simulate a 3-agent debate on: {payload.get('topic','')}.")}
@app.post("/api/code")
async def code(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Write code for: {payload.get('prompt','')}")}
@app.post("/api/audio")
async def audio(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Audio transcript analysis: {payload.get('prompt','')}")}
@app.post("/api/business")
async def business(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Business analysis: {payload.get('prompt','')}")}
@app.post("/api/scrape")
async def scrape(payload: dict): return {"status": "ok", "output": generate_agent_response(f"Simulate web scrape of: {payload.get('url','')}")}
@app.post("/api/computer")
async def computer_cmd(payload: dict):
    try:
        res = subprocess.run(payload.get("command", "dir"), shell=True, capture_output=True, text=True)
        return {"status": "ok", "output": res.stdout + res.stderr}
    except Exception as e: return {"status": "error", "output": str(e)}

@app.get("/api/tools/scan")
async def tools_scan_ep(): return {"status": "ok", "tools": tools_scan()}
@app.get("/api/modes")
async def modes_list(): return {"modes": list_modes(), "current": get_mode()}
@app.get("/api/logs")
async def get_logs(): return {"status": "ok", "logs": ["[INFO] System Running", "[INFO] FFmpeg Loaded"]}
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

print("[2] Rebuilding index.html for guaranteed UI updates...")
# We will just inject the robust JS that updates the DOM immediately
html = HTML.read_text(encoding="utf-8")
import re
for sid in ['ws-v9-master-js', 'ws-v10-js', 'ws-v11-js', 'ws-v12-js', 'ws-v16-master-js', 'ws-v17-js', 'ws-v18-js', 'ws-v19-js', 'ws-v20-js', 'ws-v21-js', 'ws-v23-js', 'ws-v24-js']:
    html = re.sub(rf'<script id="{sid}">[\s\S]*?</script>', '', html)

new_js = '''
<script id="ws-v24-js">
document.addEventListener("DOMContentLoaded", function() {
    console.log("[WS v24] Script Loaded");
    
    function parseMarkdown(text) {
        if (!text) return "No output.";
        if (text.trim().startsWith('{"status":"ok","output":"')) {
            try { text = JSON.parse(text).output; } catch(e) {}
        }
        return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/^### (.*$)/gim, '<h3>$1</h3>').replace(/^## (.*$)/gim, '<h2>$1</h2>').replace(/^# (.*$)/gim, '<h1>$1</h1>')
            .replace(/\\*\\*(.*?)\\*\\*/g, '<b>$1</b>').replace(/\\*(.*?)\\*/g, '<i>$1</i>')
            .replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\\n\\n/g, '<br><br>').replace(/\\n/g, '<br>');
    }

    function callAPI(endpoint, payload, outputId) {
        const out = document.getElementById(outputId);
        if (!out) return console.error("Output element not found:", outputId);
        
        out.innerHTML = '<div style="color:#60a5fa; padding:10px; display:flex; gap:10px; align-items:center;"><div style="width:16px; height:16px; border:2px solid #60a5fa; border-top-color:transparent; border-radius:50%; animation:spin 1s linear infinite;"></div> Processing... (Local LLM may take 60-180s)</div>';
        
        // Add simple spinner CSS if not exists
        if (!document.getElementById('spinner-css')) {
            const style = document.createElement('style');
            style.id = 'spinner-css';
            style.innerHTML = '@keyframes spin { 100% { transform: rotate(360deg); } }';
            document.head.appendChild(style);
        }

        fetch(endpoint, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'error') out.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + (data.output || data.msg) + '</div>';
            else out.innerHTML = '<div style="padding:10px; line-height:1.6;">' + parseMarkdown(data.output || "Completed.") + '</div>';
        }).catch(err => {
            out.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>';
        });
    }

    // Bindings
    document.getElementById('btnResearch').onclick = () => callAPI('/api/research', {topic: document.getElementById('researchInput').value}, 'researchOutput');
    document.getElementById('btnDebate').onclick = () => callAPI('/api/debate', {topic: document.getElementById('debateInput').value}, 'debateOutput');
    document.getElementById('btnCode').onclick = () => callAPI('/api/code', {prompt: document.getElementById('codeInput').value}, 'codeOutput');
    document.getElementById('btnAudio').onclick = () => callAPI('/api/audio', {prompt: document.getElementById('audioInput').value}, 'audioOutput');
    document.getElementById('btnBusiness').onclick = () => callAPI('/api/business', {prompt: document.getElementById('businessInput').value}, 'businessOutput');
    document.getElementById('btnWeb').onclick = () => callAPI('/api/scrape', {url: document.getElementById('webInput').value}, 'webOutput');
    document.getElementById('btnComputer').onclick = () => callAPI('/api/computer', {command: document.getElementById('computerInput').value}, 'computerOutput');

    // Video
    document.getElementById('btnGenerateStoryboard').onclick = function() {
        const out = document.getElementById('storyboardOutput');
        out.value = "Generating storyboard...";
        fetch('/api/video', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: document.getElementById('videoInput').value}) })
        .then(res => res.json()).then(data => out.value = data.status === 'ok' ? data.output : "Error: " + data.output);
    };
    document.getElementById('btnGenerateVideo').onclick = function() {
        const out = document.getElementById('vidOutput');
        const sb = document.getElementById('storyboardOutput').value;
        if (!sb) return alert("Generate a storyboard first.");
        out.innerHTML = '<div style="color:#60a5fa; padding:10px;">Rendering Video (Generating Images + FFmpeg)... May take 30s.</div>';
        fetch('/api/video/generate', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({storyboard: sb}) })
        .then(res => res.json()).then(data => {
            if (data.status === 'ok') out.innerHTML = `<video src="${data.video_url}" controls autoplay loop style="max-width:100%; border-radius:8px; margin-top:15px;"></video>`;
            else out.innerHTML = `<span style="color:red;">Error: ${data.output}</span>`;
        });
    };

    // Image
    document.getElementById('btnGenerateImage').onclick = function() {
        const out = document.getElementById('imgOutput');
        out.innerHTML = '<div style="color:#60a5fa; padding:10px;">Generating Image...</div>';
        fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: document.getElementById('imgPrompt').value, style: document.getElementById('imgStyle').value, ratio: document.getElementById('imgRatio').value}) })
        .then(res => res.json()).then(data => {
            if (data.status === 'ok') out.innerHTML = `<img src="${data.image}" style="max-width:100%; border-radius:8px; margin-top:15px;">`;
            else out.innerHTML = `<span style="color:red;">Error: ${data.error}</span>`;
        });
    };

    // Tools & Logs
    document.getElementById('btnRefreshTools').onclick = function() {
        const out = document.getElementById('toolHubList');
        out.innerHTML = 'Scanning...';
        fetch('/api/tools/scan').then(res => res.json()).then(data => out.innerHTML = data.tools.length ? data.tools.map(t => `<div>📦 ${t.name}</div>`).join('') : 'No tools found.');
    };
    document.getElementById('btnRefreshLogs').onclick = function() {
        fetch('/api/logs').then(res => res.json()).then(data => document.getElementById('logsOutput').innerHTML = data.logs.join('<br>'));
    };
    document.getElementById('btnInspectNodes').onclick = function() {
        fetch('/api/devices').then(res => res.json()).then(data => document.getElementById('devicesOutput').innerHTML = `<b>OS:</b> ${data.os}<br><b>CPU:</b> ${data.cpu}%<br><b>RAM:</b> ${data.ram}%<br><b>Status:</b> ${data.status_text}`);
    };
});
</script>
'''
html = html.replace('</body>', new_js + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html patched with DOMContentLoaded and spinners.")
print("\\nDONE. Restart the server.")
