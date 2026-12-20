from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"
IMG_GEN = ROOT / "core" / "media" / "image_gen.py"

print("[1] Patching Backend Global Exception Handler...")
src = MAIN.read_text(encoding="utf-8")

# Add a global handler so it NEVER returns HTML
if "@app.exception_handler(Exception)" not in src:
    handler = '''
from fastapi.responses import JSONResponse
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"status": "error", "output": str(exc), "msg": "Internal Server Error caught by global handler"}
    )
'''
    src = src.replace("app = FastAPI(", handler + "\napp = FastAPI(")

# Fix the Chat Endpoint to handle RAG timeout gracefully
chat_pattern = re.compile(r'@app\.post\("/api/chat"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware)')
new_chat = '''@app.post("/api/chat")
async def chat_endpoint(payload: dict):
    try:
        msg = payload.get("message", "")
        from core.rag.vector_store import query as rag_query
        from core.llm.engine import generate_response
        
        context = ""
        try:
            # Limit RAG context to avoid context-length crash
            hits = rag_query(msg, k=2) 
            if hits:
                context = "\\n\\nContext from uploaded files:\\n" + "\\n".join([h['text'][:1000] for h in hits])
        except Exception:
            pass
            
        prompt = msg + context
        res = generate_response(prompt)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Chat Error: {str(e)}"}

'''
if chat_pattern.search(src): src = chat_pattern.sub(new_chat, src)

MAIN.write_text(src, encoding="utf-8")
print("  -> Backend endpoints and error handlers patched.")

print("[2] Upgrading Image Generator to create Abstract Art...")
img_code = '''import os, uuid, base64
from PIL import Image, ImageDraw, ImageFilter
import random

BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
OUT = os.path.join(BASE, "workspace_downloads")
os.makedirs(OUT, exist_ok=True)

def render_card(prompt: str, style="photorealistic", width=1024, height=576):
    # Generate procedural abstract art based on the prompt hash
    random.seed(prompt)
    img = Image.new("RGB", (width, height), (10, 15, 30))
    d = ImageDraw.Draw(img)
    
    # Colors based on style
    colors = [(30, 60, 120), (120, 30, 120), (30, 120, 80)]
    if style == "cyberpunk": colors = [(255, 0, 150), (0, 255, 255), (100, 0, 255)]
    elif style == "anime": colors = [(255, 182, 193), (135, 206, 235), (255, 255, 224)]
    elif style == "oil_painting": colors = [(139, 69, 19), (85, 107, 47), (210, 180, 140)]
    
    # Draw random overlapping circles/shapes
    for _ in range(40):
        c = random.choice(colors)
        x = random.randint(0, width)
        y = random.randint(0, height)
        r = random.randint(50, 300)
        d.ellipse([x-r, y-r, x+r, y+r], fill=c, outline=None)
        
    # Apply a blur to make it look like a gradient
    img = img.filter(ImageFilter.GaussianBlur(radius=40))
    
    # Draw text overlay
    d = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\\Windows"), "Fonts", "segoeuib.ttf"), 30)
    except:
        font = None
        
    text = f"Prompt: {prompt}"
    d.text((30, height-60), text, font=font, fill=(255, 255, 255))

    path = os.path.join(OUT, f"{uuid.uuid4().hex}.png")
    img.save(path, "PNG")
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    return "data:image/png;base64," + b64, path
'''
IMG_GEN.write_text(img_code, encoding="utf-8")
print("  -> Image generator upgraded.")

print("[3] Completely Rebuilding the Tool Hub Panel HTML and JS...")
html = HTML.read_text(encoding="utf-8")

# Replace the entire Panel Registry HTML
tool_html = '''<div id="panel-registry" class="view-panel">
    <div class="panel-header"><div class="panel-title">🛠️ Tool Hub & Registry</div></div>
    <div class="content-area">
        <div class="card" style="background:#1e293b; padding:20px; border-radius:8px; margin-bottom:20px;">
            <h3>Add Repository / Tool</h3>
            <div style="display:flex; gap:10px; margin-top:10px;">
                <input type="text" placeholder="https://github.com/user/repo" style="flex:1; background:#0f172a; color:white; border:1px solid #334155; padding:10px; border-radius:6px;">
                <button class="btn-execute" style="background:#10b981; color:white; padding:10px 20px; border:none; border-radius:6px; cursor:pointer;">Add</button>
                <button id="btnRefreshTools" class="btn-execute" style="background:#3b82f6; color:white; padding:10px 20px; border:none; border-radius:6px; cursor:pointer;">Refresh</button>
            </div>
        </div>
        <div class="card" style="background:#1e293b; padding:20px; border-radius:8px;">
            <h3>Registered Tools</h3>
            <div id="toolHubList" style="margin-top:15px; color:#cbd5e1;">
                Click Refresh to scan local tools directory.
            </div>
        </div>
    </div>
</div>'''
html = re.sub(r'<div id="panel-registry"[\s\S]*?(?=<div id="panel-workflow"|<div id="panel-security"|<div id="panel-logs")', tool_html + '\n\n', html)

# Inject the robust V11 JS
new_js = '''
<script id="ws-v11-js">
(function(){
    console.log("WS v11 Engine Loaded");

    // ==========================================
    // FIX 1: Global API Fetcher with Error Handling
    // ==========================================
    window.apiCall = function(url, payload, outputElementId) {
        var out = document.getElementById(outputElementId);
        if(out) out.innerHTML = '<div style="color:#60a5fa;">Processing (Local LLM may take 60-180s)...</div>';
        
        fetch(url, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            if(data.status === 'error') {
                if(out) out.innerHTML = '<div style="color:#ef4444;">Error: ' + (data.output || data.msg || 'Unknown error') + '</div>';
            } else {
                if(out) out.innerHTML = '<div style="white-space: pre-wrap;">' + (data.output || data.response || 'Task completed.') + '</div>';
            }
        })
        .catch(err => {
            if(out) out.innerHTML = '<div style="color:#ef4444;">Network Error: ' + err + '</div>';
        });
    };

    // ==========================================
    // FIX 2: Re-wire All Agent Buttons
    // ==========================================
    setTimeout(() => {
        // Chat
        var btnChat = document.getElementById('btnSend');
        if(btnChat) btnChat.onclick = function() {
            var m = document.getElementById('chatInput').value;
            if(!m) return;
            var stream = document.getElementById('chatStream');
            stream.innerHTML += '<div class="message-bubble" style="text-align:right; color:white; background:#2563eb; padding:10px; margin:10px; border-radius:8px;">' + m + '</div>';
            document.getElementById('chatInput').value = '';
            
            fetch('/api/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: m}) })
                .then(r => r.json())
                .then(data => {
                    var res = data.status === 'error' ? '<span style="color:red;">' + data.output + '</span>' : data.output;
                    stream.innerHTML += '<div class="message-bubble message-agent" style="padding:10px; margin:10px; background:#1e293b; border-radius:8px;"><div class="agent-name">OrchestratorAgent:</div>' + res + '</div>';
                });
        };

        // Image Studio
        var btnImg = document.getElementById('btnGenerateImage');
        if(btnImg) btnImg.onclick = function() {
            var p = document.getElementById('imgPrompt').value;
            var s = document.getElementById('imgStyle').value;
            var r = document.getElementById('imgRatio').value;
            var out = document.getElementById('imgOutput');
            if(!p) return alert("Enter a prompt");
            out.innerHTML = '<div style="color:#60a5fa;">Rendering Art...</div>';
            
            fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
                .then(r => r.json())
                .then(data => {
                    if(data.status === 'ok') out.innerHTML = '<img src="' + data.image + '" style="max-width:100%; max-height:500px; object-fit:contain; border-radius:8px; border:1px solid #334155;">';
                    else out.innerHTML = '<div style="color:red;">' + data.error + '</div>';
                });
        };
        
        // Tool Hub Refresh
        var btnTools = document.getElementById('btnRefreshTools');
        if(btnTools) btnTools.onclick = function() {
            var list = document.getElementById('toolHubList');
            list.innerHTML = 'Scanning...';
            fetch('/api/tools/scan').then(r=>r.json()).then(data => {
                if(!data.tools || data.tools.length === 0) list.innerHTML = '<div style="color:#94a3b8;">No tools found.</div>';
                else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px; border-radius:4px;">' + t.name + '</div>').join('');
            });
        };
    }, 1500);
})();
</script>
'''
html = re.sub(r'<script id="ws-v10-js">[\s\S]*?</script>', '', html)
html = re.sub(r'<script id="ws-v11-js">[\s\S]*?</script>', '', html)
html = html.replace('</body>', new_js + '\n</body>')

HTML.write_text(html, encoding="utf-8")
print("  -> Frontend JS fully rebuilt.")
print("\\nDONE. Restart the server.")
