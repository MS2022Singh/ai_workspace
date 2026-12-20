from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Adding missing /api/audio endpoint...")
src = MAIN.read_text(encoding="utf-8")
if "/api/audio" not in src:
    src = src.replace('@app.post("/api/business")', '@app.post("/api/audio")\nasync def audio(payload: dict): return {"status": "ok", "output": "Audio processing task: " + payload.get("prompt","")}\n\n@app.post("/api/business")')
    MAIN.write_text(src, encoding="utf-8")

print("[2] Rebuilding UI Javascript for universal binding...")
html = HTML.read_text(encoding="utf-8")

# Strip all previous JS injections
for sid in ['ws-v9-master-js', 'ws-v10-js', 'ws-v11-js', 'ws-v12-js', 'ws-v16-master-js', 'ws-v17-js', 'ws-v18-js']:
    html = re.sub(rf'<script id="{sid}">[\s\S]*?</script>', '', html)

# Inject robust universal JS
js_fix = '''
<script id="ws-v18-js">
(function(){
    console.log("[WS v18] Universal UI Engine Loaded");

    // 1. Robust JSON cleaner (fixes the raw JSON text issue)
    function cleanOutput(text) {
        if (!text) return "Task completed.";
        text = String(text).trim();
        if (text.startsWith('{"status":"ok","output":"')) {
            try {
                let json = JSON.parse(text);
                return json.output || text;
            } catch(e) {}
        }
        // Format paragraphs
        return text
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/\\n\\n/g, "<br><br>")
            .replace(/\\n/g, "<br>")
            .replace(/\\*\\*(.*?)\\*\\*/g, "<b>$1</b>");
    }

    // 2. Universal API Caller
    function callAPI(endpoint, payload, outputEl) {
        if(outputEl) outputEl.innerHTML = '<div style="color:#60a5fa; padding:10px;">Processing... (Local AI may take 30-180s)</div>';
        
        fetch(endpoint, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            if(!outputEl) return;
            let rawText = data.output || data.text || data.result || "";
            if (data.status === 'error') {
                outputEl.innerHTML = '<div style="color:#ef4444; padding:10px;">Error: ' + rawText + '</div>';
            } else {
                outputEl.innerHTML = '<div style="padding:10px; line-height:1.6; white-space:pre-wrap;">' + cleanOutput(rawText) + '</div>';
            }
        }).catch(err => {
            if(outputEl) outputEl.innerHTML = '<div style="color:#ef4444; padding:10px;">Network Error: ' + err + '</div>';
        });
    }

    // 3. Universal Event Listener
    const boundButtons = new WeakSet();
    
    function bindButtons() {
        document.querySelectorAll('button').forEach(btn => {
            if (boundButtons.has(btn)) return;
            boundButtons.add(btn);

            // Chat
            if (btn.id === 'btnSend' || btn.textContent.includes('Execute') && btn.closest('#panel-chat')) {
                btn.onclick = function() {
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
                        if(el) el.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' + cleanOutput(data.output);
                        stream.scrollTop = stream.scrollHeight;
                    });
                };
            }

            // Image Studio
            if (btn.textContent.includes('Render Image')) {
                btn.onclick = function() {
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
            if (btn.id === 'btnRefreshTools' || btn.textContent.includes('Refresh') && btn.closest('#panel-tools')) {
                btn.onclick = function() {
                    var panel = btn.closest('.view-panel');
                    var list = panel.querySelector('.content-area');
                    list.innerHTML = 'Scanning...';
                    fetch('/api/tools/scan').then(r => r.json()).then(data => {
                        if(!data.tools || data.tools.length === 0) list.innerHTML = '<div style="color:#94a3b8; padding:10px;">No tools found.</div>';
                        else list.innerHTML = data.tools.map(t => '<div style="background:#0f172a; padding:10px; margin:5px; border-radius:4px;">' + t.name + '</div>').join('');
                    });
                };
            }

            // Generic Panels (Research, Debate, Video, Code, Computer, Web, Business)
            const panel = btn.closest('.view-panel');
            if (panel && !['panel-chat', 'panel-image', 'panel-tools'].includes(panel.id)) {
                btn.onclick = function() {
                    const inputEl = panel.querySelector('input:not([type="hidden"]), textarea');
                    const val = inputEl ? inputEl.value : "";
                    let outEl = panel.querySelector('.content-area');
                    
                    // Map panel ID to endpoint
                    const endpoints = {
                        'panel-research': '/api/research',
                        'panel-debate': '/api/debate',
                        'panel-video': '/api/video',
                        'panel-code': '/api/code',
                        'panel-computer': '/api/computer',
                        'panel-web': '/api/scrape',
                        'panel-business': '/api/business',
                        'panel-audio': '/api/audio',
                        'panel-logs': '/api/logs',
                        'panel-devices': '/api/devices'
                    };
                    
                    const endpoint = endpoints[panel.id];
                    if (endpoint) {
                        if (panel.id === 'panel-computer') {
                            callAPI(endpoint, {command: val}, outEl);
                        } else if (panel.id === 'panel-logs' || panel.id === 'panel-devices') {
                            fetch(endpoint).then(r => r.json()).then(data => {
                                if(panel.id === 'panel-logs') outEl.innerHTML = data.logs.map(l => '<div>' + l + '</div>').join('');
                                else outEl.innerHTML = '<b>OS:</b> ' + data.os + '<br><b>CPU:</b> ' + data.cpu + '%<br><b>RAM:</b> ' + data.ram + '%';
                            });
                        } else {
                            // Generic POST
                            let key = (panel.id === 'panel-web') ? 'url' : 'prompt';
                            if (panel.id === 'panel-research' || panel.id === 'panel-debate') key = 'topic';
                            callAPI(endpoint, { [key]: val }, outEl);
                        }
                    }
                };
            }
        });
    }

    // Run binding continuously to catch dynamically loaded panels
    setInterval(bindButtons, 500);
})();
</script>
'''
html = html.replace('</body>', js_fix + '\n</body>')
HTML.write_text(html, encoding="utf-8")
print("  -> index.html fixed with universal JS.")
print("\nDONE. Restart the server.")
