from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Fixing Backend Endpoints (Video, Image, Tools)...")
src = MAIN.read_text(encoding="utf-8")

# 1. Fix Video Studio API to return graceful JSON instead of 500 HTML
video_pattern = re.compile(r'@app\.post\("/api/video"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware)')
new_video = '''@app.post("/api/video")
async def video_agent(payload: dict):
    try:
        prompt = payload.get("prompt", "")
        from core.llm.engine import generate_response
        res = generate_response(f"Write a detailed video storyboard for: {prompt}")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Video Engine Error: {str(e)}"}

'''
if video_pattern.search(src): src = video_pattern.sub(new_video, src)

# 2. Fix Image API to accept styles and ratio
img_pattern = re.compile(r'@app\.post\("/api/image"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware)')
new_img = '''@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        
        from core.media.image_gen import render_card
        # Simple ratio logic
        w, h = 1024, 576
        if ratio == "1:1": w, h = 1024, 1024
        elif ratio == "9:16": w, h = 576, 1024
        
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "error": str(e)}

'''
if img_pattern.search(src): src = img_pattern.sub(new_img, src)

MAIN.write_text(src, encoding="utf-8")

print("[2] Rewriting UI Panels (Image, Video, Tool Hub)...")
html = HTML.read_text(encoding="utf-8")

# --- Rewrite Image Panel ---
img_html = '''<div id="panel-image" class="view-panel">
    <div class="panel-header"><div class="panel-title">?? Generative Image Studio</div></div>
    <div class="content-area">
        <div class="card" style="background:#1e293b; padding:20px; border-radius:8px;">
            <h3>Visual Renderer & Upscaler</h3>
            <label style="display:block; margin-top:10px; color:#94a3b8;">Prompt</label>
            <textarea id="imgPrompt" class="command-input" style="width:100%; height:80px; background:#0f172a; color:white; border:1px solid #334155; padding:10px; border-radius:6px;" placeholder="Describe the image..."></textarea>
            <div style="display:flex; gap:15px; margin-top:15px;">
                <div style="flex:1;">
                    <label style="color:#94a3b8;">Style</label>
                    <select id="imgStyle" class="command-input" style="width:100%; background:#0f172a; color:white; padding:10px; border-radius:6px;">
                        <option value="photorealistic">Photorealistic</option>
                        <option value="cyberpunk">Cyberpunk Neon</option>
                        <option value="anime">Anime / Vector</option>
                        <option value="3d_render">3D Render</option>
                        <option value="oil_painting">Oil Painting</option>
                    </select>
                </div>
                <div style="flex:1;">
                    <label style="color:#94a3b8;">Aspect Ratio</label>
                    <select id="imgRatio" class="command-input" style="width:100%; background:#0f172a; color:white; padding:10px; border-radius:6px;">
                        <option value="16:9">16:9 (Landscape)</option>
                        <option value="1:1">1:1 (Square)</option>
                        <option value="9:16">9:16 (Portrait)</option>
                    </select>
                </div>
            </div>
            <button class="btn-execute" id="btnGenerateImage" style="margin-top:20px; background:#10b981; color:white; padding:10px 20px; border:none; border-radius:6px; cursor:pointer;">?? Render Image</button>
        </div>
        <div id="imgOutput" style="margin-top:20px;"></div>
    </div>
</div>'''

html = re.sub(r'<div id="panel-image"[\s\S]*?(?=<div id="panel-video"|<div id="panel-audio")', img_html + '\n\n', html)

# --- Rewrite Tool Hub Container ---
tool_html = '''<div id="panel-registry" class="view-panel">
    <div class="panel-header"><div class="panel-title">??? Tool Hub & Registry</div></div>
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
html = re.sub(r'<div id="panel-registry"[\s\S]*?(?=<div id="panel-workflow"|<div id="panel-security")', tool_html + '\n\n', html)


print("[3] Injecting New UI JavaScript (Uploads, Image, Tools)...")
new_js = '''
<script id="ws-v10-js">
(function(){
    console.log("WS v10 Engine Loaded");

    // ==========================================
    // FIX 1: UNIVERSAL FILE UPLOAD (No more text dump)
    // ==========================================
    document.addEventListener('click', function(e) {
        if (e.target && e.target.id === 'chat-attach-btn') {
            e.stopPropagation();
            var fi = document.getElementById('ws-file-uploader');
            if (!fi) {
                fi = document.createElement('input');
                fi.type = 'file';
                fi.id = 'ws-file-uploader';
                fi.style.display = 'none';
                fi.onchange = function(ev) {
                    var file = ev.target.files[0];
                    if (!file) return;
                    
                    var stream = document.getElementById('chatStream');
                    var msg = document.createElement('div');
                    msg.className = 'message-bubble message-agent';
                    msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> Uploading and indexing <b>' + file.name + '</b>...';
                    if(stream) stream.appendChild(msg);

                    var formData = new FormData();
                    formData.append('file', file);
                    
                    fetch('/api/learn/file', { method: 'POST', body: formData })
                        .then(r => r.json())
                        .then(data => {
                            if(data.status === 'ok') {
                                msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ? Successfully indexed <b>' + file.name + '</b> (' + data.chunks + ' chunks). You can now ask questions about this file.';
                            } else {
                                msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ? Failed to index: ' + data.msg;
                            }
                        }).catch(err => {
                            msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ? Network Error: ' + err;
                        });
                };
                document.body.appendChild(fi);
            }
            fi.click();
        }
    }, true);

    // ==========================================
    // FIX 2: IMAGE STUDIO WIRING
    // ==========================================
    setTimeout(function(){
        var btn = document.getElementById('btnGenerateImage');
        if(btn) {
            btn.onclick = function() {
                var p = document.getElementById('imgPrompt').value;
                var s = document.getElementById('imgStyle').value;
                var r = document.getElementById('imgRatio').value;
                var out = document.getElementById('imgOutput');
                
                if(!p) { alert("Please enter a prompt."); return; }
                out.innerHTML = '<div style="color:#60a5fa; padding:10px;">?? Rendering... Please wait.</div>';
                
                fetch('/api/image', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({prompt: p, style: s, ratio: r})
                })
                .then(res => res.json())
                .then(data => {
                    if(data.status === 'ok') {
                        out.innerHTML = '<img src="' + data.image + '" style="max-width:100%; max-height:500px; object-fit:contain; border-radius:8px; border:1px solid #334155;">';
                    } else {
                        out.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + data.error + '</div>';
                    }
                }).catch(err => {
                    out.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>';
                });
            };
        }
    }, 1000);

    // ==========================================
    // FIX 3: TOOL HUB WIRING
    // ==========================================
    function loadTools() {
        var list = document.getElementById('toolHubList');
        if(!list) return;
        list.innerHTML = '<span style="color:#60a5fa;">Scanning...</span>';
        
        fetch('/api/tools/scan')
            .then(r => r.json())
            .then(data => {
                if(!data.tools || data.tools.length === 0) {
                    list.innerHTML = '<div style="color:#94a3b8;">No tools found in local directory. Paste a GitHub URL above to add one.</div>';
                } else {
                    var html = '';
                    data.tools.forEach(t => {
                        html += '<div style="background:#0f172a; padding:15px; margin-bottom:10px; border-radius:6px; border-left:3px solid #3b82f6;">';
                        html += '<b>' + t.name + '</b><br><span style="font-size:12px; color:#94a3b8;">' + (t.readme ? t.readme.substring(0,100) : 'No README') + '</span></div>';
                    });
                    list.innerHTML = html;
                }
            })
            .catch(e => {
                list.innerHTML = '<div style="color:#ef4444;">Error: ' + e + '</div>';
            });
    }
    
    setTimeout(function(){
        var btn = document.getElementById('btnRefreshTools');
        if(btn) btn.onclick = loadTools;
    }, 1000);
    
    // Auto-load tools when clicking the panel
    document.querySelectorAll('.nav-item').forEach(n => {
        n.addEventListener('click', function() {
            if(this.dataset.target === 'panel-registry') setTimeout(loadTools, 100);
        });
    });

})();
</script>
'''

# Remove any old v9 scripts and append v10
html = re.sub(r'<script id="ws-v9-master-js">[\s\S]*?</script>', '', html)
html = html.replace('</body>', new_js + '\n</body>')

HTML.write_text(html, encoding="utf-8")
print("\\nDONE. Restart the server.")
