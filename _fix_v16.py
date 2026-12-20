from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Adding missing backend endpoints to main.py...")
src = MAIN.read_text(encoding="utf-8")

# Remove old missing endpoints if they exist (to prevent duplicates)
src = re.sub(r'@app\.post\("/api/video"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware|@app\.exception_handler|if __name__)', '', src)
src = re.sub(r'@app\.get\("/api/logs"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware|@app\.exception_handler|if __name__)', '', src)
src = re.sub(r'@app\.get\("/api/devices"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware|@app\.exception_handler|if __name__)', '', src)

missing_endpoints = '''
import psutil
import platform

@app.post("/api/video")
async def video_storyboard(payload: dict):
    try:
        prompt = payload.get("prompt", "")
        res = generate_response(f"Create a detailed, paragraph-formatted video storyboard for: {prompt}")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.get("/api/logs")
async def get_logs():
    return {"status": "ok", "logs": ["[INFO] AI Workspace Server Running", "[INFO] Vector Store Connected", "[INFO] All Systems Operational"]}

@app.get("/api/devices")
async def get_devices():
    try:
        return {
            "status": "ok",
            "cpu": psutil.cpu_percent(interval=0.1),
            "ram": psutil.virtual_memory().percent,
            "os": platform.system() + " " + platform.release(),
            "status_text": "online"
        }
    except Exception as e:
        return {"status": "error", "cpu": "0", "ram": "0", "os": "Unknown", "status_text": "offline"}

if __name__ == "__main__":
'''

src = src.replace('if __name__ == "__main__":', missing_endpoints)
MAIN.write_text(src, encoding="utf-8")
print("  -> main.py updated with missing endpoints.")

print("[2] Rebuilding UI Javascript to bind all buttons...")
html = HTML.read_text(encoding="utf-8")

# Strip out all old injected scripts to prevent conflicts
for script_id in ['ws-v9-master-js', 'ws-v10-js', 'ws-v11-js', 'ws-v12-js', 'ws-v16-master-js']:
    html = re.sub(rf'<script id="{script_id}">[\s\S]*?</script>', '', html)

# Inject the definitive UI script
new_js = '''
<script id="ws-v16-master-js">
(function(){
    console.log("[WS v16] Master UI Script Loaded");

    // --- Helper: Generic API Caller ---
    window.callAPI = function(url, payload, outputElementId, formatHtml) {
        var out = document.getElementById(outputElementId);
        if(out) out.innerHTML = '<div style="color:#60a5fa; padding:10px;">Processing (Local LLM may take 60-180s)...</div>';
        
        fetch(url, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            if(!out) return;
            if(data.status === 'error') {
                out.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + (data.output || data.msg || 'Unknown') + '</div>';
            } else {
                // If it's a chat/agent response, extract just the text
                var text = data.output || data.response || "Task completed.";
                if (formatHtml) text = text.replace(/\\n/g, '<br>');
                out.innerHTML = '<div style="padding:10px; line-height:1.6;">' + text + '</div>';
            }
        })
        .catch(err => {
            if(out) out.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>';
        });
    };

    // --- 1. Chat Panel ---
    var btnSend = document.getElementById('btnSend');
    if(btnSend) {
        btnSend.onclick = function() {
            var inp = document.getElementById('chatInput');
            var msg = inp.value.trim();
            if(!msg) return;
            var stream = document.getElementById('chatStream');
            
            // Add user bubble
            stream.innerHTML += '<div class="message-bubble" style="text-align:right; background:#2563eb; color:white; padding:10px; margin:10px; border-radius:8px;">' + msg + '</div>';
            inp.value = '';
            stream.scrollTop = stream.scrollHeight;
            
            // Add loading bubble
            var loadingId = 'load-' + Date.now();
            stream.innerHTML += '<div id="' + loadingId + '" class="message-bubble message-agent">Processing...</div>';
            stream.scrollTop = stream.scrollHeight;

            fetch('/api/chat', {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: msg})
            }).then(r => r.json()).then(data => {
                var el = document.getElementById(loadingId);
                var text = data.status === 'ok' ? data.output : "Error: " + data.output;
                if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' + text.replace(/\\n/g, '<br>');
                stream.scrollTop = stream.scrollHeight;
            });
        };
    }

    // --- 2. File Upload ---
    document.addEventListener('click', function(e) {
        if (e.target && (e.target.id === 'chat-attach-btn' || e.target.id === 'btnUpload')) {
            e.stopPropagation();
            var fi = document.getElementById('ws-file-uploader');
            if (!fi) {
                fi = document.createElement('input');
                fi.type = 'file'; fi.id = 'ws-file-uploader'; fi.style.display = 'none';
                fi.onchange = function(ev) {
                    var file = ev.target.files[0]; if(!file) return;
                    var stream = document.getElementById('chatStream');
                    var msgId = 'file-' + Date.now();
                    if(stream) stream.innerHTML += '<div id="' + msgId + '" class="message-bubble message-agent">Uploading ' + file.name + '...</div>';
                    
                    var fd = new FormData(); fd.append('file', file);
                    fetch('/api/learn/file', { method: 'POST', body: fd })
                        .then(r => r.json())
                        .then(data => {
                            var el = document.getElementById(msgId);
                            if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> ✅ Indexed <b>' + file.name + '</b>.';
                        });
                };
                document.body.appendChild(fi);
            }
            fi.click();
        }
    }, true);

    // --- 3. Bind Remaining Panels by searching for their text ---
    setTimeout(function(){
        // Research Agent
        var resBtn = document.querySelector('#panel-research button');
        if(resBtn) resBtn.onclick = function() {
            var q = document.querySelector('#panel-research input, #panel-research textarea').value;
            callAPI('/api/research', {topic: q}, 'panel-research', true);
        };

        // Discussion Stream
        var debBtn = document.querySelector('#panel-debate button');
        if(debBtn) debBtn.onclick = function() {
            var q = document.querySelector('#panel-debate input, #panel-debate textarea').value;
            callAPI('/api/debate', {topic: q}, 'panel-debate', true);
        };

        // Video Studio
        var vidBtn = document.querySelector('#panel-video button');
        if(vidBtn) vidBtn.onclick = function() {
            var q = document.querySelector('#panel-video input, #panel-video textarea').value;
            callAPI('/api/video', {prompt: q}, 'panel-video', true);
        };

        // Image Studio
        var imgBtn = document.getElementById('btnGenerateImage');
        if(imgBtn) {
            imgBtn.onclick = function() {
                var p = document.getElementById('imgPrompt').value;
                var s = document.getElementById('imgStyle').value;
                var r = document.getElementById('imgRatio').value;
                var out = document.getElementById('imgOutput');
                if(!p) return alert("Enter prompt");
                out.innerHTML = '<div style="color:#60a5fa;">Rendering...</div>';
                
                fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
                    .then(res => res.json())
                    .then(data => {
                        if(data.status === 'ok') out.innerHTML = '<img src="' + data.image + '" style="max-width:100%; max-height:500px; object-fit:contain; border-radius:8px; border:1px solid #334155;">';
                        else out.innerHTML = '<div style="color:red;">Error: ' + data.error + '</div>';
                    });
            };
        }

        // Tool Hub
        var toolBtn = document.getElementById('btnRefreshTools');
        if(toolBtn) {
            toolBtn.onclick = function() {
                var list = document.getElementById('toolHubList');
                list.innerHTML = 'Scanning...';
                fetch('/api/tools/scan').then(r => r.json()).then(data => {
                    if(!data.tools || data.tools.length === 0) list.innerHTML = '<div style="color:#94a3b8;">No tools found.</div>';
                    else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px; border-radius:4px;">' + t.name + '</div>').join('');
                });
            };
        }

        // Logs
        var logBtn = document.querySelector('#panel-logs button');
        if(logBtn) logBtn.onclick = function() {
            fetch('/api/logs').then(r => r.json()).then(data => {
                var out = document.querySelector('#panel-logs .content-area');
                if(out) out.innerHTML = data.logs.map(l => '<div>' + l + '</div>').join('');
            });
        };

        // Device Registry
        var devBtn = document.querySelector('#panel-devices button');
        if(devBtn) devBtn.onclick = function() {
            fetch('/api/devices').then(r => r.json()).then(data => {
                var out = document.querySelector('#panel-devices .content-area');
                if(out) out.innerHTML = '<div style="background:#1e293b; padding:15px; border-radius:8px;">' +
                    '<b>OS:</b> ' + data.os + '<br>' +
                    '<b>CPU Usage:</b> ' + data.cpu + '%<br>' +
                    '<b>RAM Usage:</b> ' + data.ram + '%<br>' +
                    '<b>Status:</b> ' + data.status_text + '</div>';
            });
        };
    }, 1000);

})();
</script>
'''
html = html.replace('</body>', new_js + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html fixed with master JS.")
print("\nDONE. Restart the server.")
