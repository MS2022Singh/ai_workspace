from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Fixing backend syntax error and endpoints...")
src = MAIN.read_text(encoding="utf-8")

# 1. Fix the broken /api/chat endpoint (line 295 SyntaxError)
chat_pattern = re.compile(r'@app\.post\("/api/chat"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware|@app\.exception_handler)')
clean_chat = '''@app.post("/api/chat")
async def chat_endpoint(payload: dict):
    try:
        msg = payload.get("message", "")
        from core.rag.vector_store import query as rag_query
        from core.llm.engine import generate_response
        
        context = ""
        try:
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
if chat_pattern.search(src):
    src = chat_pattern.sub(lambda m: clean_chat, src)

# 2. Add Global Exception Handler (ensures JSON errors, not HTML)
if "@app.exception_handler(Exception)" not in src:
    handler = '''
from fastapi.responses import JSONResponse
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})
'''
    src = src.replace("app = FastAPI(", handler + "\napp = FastAPI(")

# 3. Fix /api/image to use local abstract renderer (No 402 Paid Error)
img_pattern = re.compile(r'@app\.post\("/api/image"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware|@app\.exception_handler)')
clean_img = '''@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        
        from core.media.image_gen import render_card
        w, h = 1024, 576
        if ratio == "1:1": w, h = 1024, 1024
        elif ratio == "9:16": w, h = 576, 1024
        
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "output": str(e)}
'''
if img_pattern.search(src): src = img_pattern.sub(lambda m: clean_img, src)

MAIN.write_text(src, encoding="utf-8")
print("  -> main.py fixed.")

print("[2] Rebuilding Image Generator (Abstract Art)...")
IMG_GEN = ROOT / "core" / "media" / "image_gen.py"
img_code = '''import os, uuid, base64
from PIL import Image, ImageDraw, ImageFilter
import random

BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
OUT = os.path.join(BASE, "workspace_downloads")
os.makedirs(OUT, exist_ok=True)

def render_card(prompt: str, style="photorealistic", width=1024, height=576):
    random.seed(prompt)
    img = Image.new("RGB", (width, height), (10, 15, 30))
    d = ImageDraw.Draw(img)
    
    colors = [(30, 60, 120), (120, 30, 120), (30, 120, 80)]
    if style == "cyberpunk": colors = [(255, 0, 150), (0, 255, 255), (100, 0, 255)]
    elif style == "anime": colors = [(255, 182, 193), (135, 206, 235), (255, 255, 224)]
    elif style == "oil_painting": colors = [(139, 69, 19), (85, 107, 47), (210, 180, 140)]
    
    for _ in range(40):
        c = random.choice(colors)
        x = random.randint(0, width)
        y = random.randint(0, height)
        r = random.randint(50, 300)
        d.ellipse([x-r, y-r, x+r, y+r], fill=c, outline=None)
        
    img = img.filter(ImageFilter.GaussianBlur(radius=40))
    d = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\\Windows"), "Fonts", "segoeuib.ttf"), 30)
    except:
        font = None
        
    d.text((30, height-60), f"Prompt: {prompt}", font=font, fill=(255, 255, 255))

    path = os.path.join(OUT, f"{uuid.uuid4().hex}.png")
    img.save(path, "PNG")
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    return "data:image/png;base64," + b64, path
'''
IMG_GEN.write_text(img_code, encoding="utf-8")

print("[3] Rebuilding UI Javascript & Tool Hub...")
html = HTML.read_text(encoding="utf-8")

# Strip old injected scripts
html = re.sub(r'<script id="ws-v9-master-js">[\s\S]*?</script>', '', html)
html = re.sub(r'<script id="ws-v10-js">[\s\S]*?</script>', '', html)
html = re.sub(r'<script id="ws-v11-js">[\s\S]*?</script>', '', html)

# Inject robust v12 JS
new_js = '''
<script id="ws-v12-js">
(function(){
    // 1. Fix Uploads
    document.addEventListener('click', function(e) {
        if (e.target && e.target.id === 'chat-attach-btn') {
            e.stopPropagation();
            var fi = document.getElementById('ws-file-uploader');
            if (!fi) {
                fi = document.createElement('input');
                fi.type = 'file'; fi.id = 'ws-file-uploader'; fi.style.display = 'none';
                fi.onchange = function(ev) {
                    var file = ev.target.files[0]; if(!file) return;
                    var msg = document.createElement('div');
                    msg.className = 'message-bubble message-agent';
                    msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> Uploading <b>' + file.name + '</b>...';
                    document.getElementById('chatStream').appendChild(msg);
                    
                    var fd = new FormData(); fd.append('file', file);
                    fetch('/api/learn/file', { method: 'POST', body: fd })
                        .then(r => r.json())
                        .then(data => {
                            if(data.status === 'ok') msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ✅ Indexed <b>' + file.name + '</b>. Ready to answer.';
                            else msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ❌ Failed: ' + data.msg;
                        });
                };
                document.body.appendChild(fi);
            }
            fi.click();
        }
    }, true);

    // 2. Wire Image Studio
    setTimeout(function(){
        var btn = document.getElementById('btnGenerateImage');
        if(btn) {
            btn.onclick = function() {
                var p = document.getElementById('imgPrompt').value;
                var s = document.getElementById('imgStyle').value;
                var r = document.getElementById('imgRatio').value;
                var out = document.getElementById('imgOutput');
                if(!p) return alert("Enter prompt");
                out.innerHTML = 'Rendering...';
                fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
                    .then(res => res.json())
                    .then(data => {
                        if(data.status === 'ok') out.innerHTML = '<img src="' + data.image + '" style="max-width:100%; max-height:500px; object-fit:contain; border-radius:8px;">';
                        else out.innerHTML = '<div style="color:red;">Error: ' + data.error + '</div>';
                    });
            };
        }
    }, 1000);

    // 3. Wire Tool Hub
    function loadTools() {
        var list = document.getElementById('toolHubList');
        if(!list) return;
        list.innerHTML = 'Scanning...';
        fetch('/api/tools/scan').then(r => r.json()).then(data => {
            if(!data.tools || data.tools.length === 0) list.innerHTML = 'No tools found.';
            else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px;">' + t.name + '</div>').join('');
        });
    }
    setTimeout(function(){
        var btn = document.getElementById('btnRefreshTools');
        if(btn) btn.onclick = loadTools;
    }, 1000);
})();
</script>
'''
html = html.replace('</body>', new_js + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html fixed.")

print("\nDONE. Restart the server.")
