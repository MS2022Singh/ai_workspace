from pathlib import Path
import shutil

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
HTML = ROOT / "ui" / "index.html"

print("[1] Backing up current index.html...")
if HTML.exists(): shutil.copy(HTML, ROOT / "index_broken_v19.html")

print("[2] Completely rebuilding index.html with clean layout, markdown parser, and fixed uploader...")

# We are rebuilding the entire HTML to ensure no legacy CSS/JS interferes
html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI WORKSPACE OS v5.0</title>
    <style>
        :root { --bg: #0f172a; --panel: #1e293b; --border: #334155; --text: #e2e8f0; --accent: #3b82f6; --success: #10b981; }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: var(--bg); color: var(--text); height: 100vh; overflow: hidden; display: flex; }
        
        /* Sidebar */
        .sidebar { width: 260px; background: #020617; border-right: 1px solid var(--border); display: flex; flex-direction: column; flex-shrink: 0; overflow-y: auto; }
        .sidebar-header { padding: 20px; font-size: 1.2rem; font-weight: bold; color: white; border-bottom: 1px solid var(--border); }
        .nav-item { padding: 12px 20px; cursor: pointer; color: #94a3b8; font-size: 0.95rem; border-left: 3px solid transparent; transition: all 0.2s; }
        .nav-item:hover { background: #0f172a; color: white; }
        .nav-item.active { background: #1e293b; color: white; border-left-color: var(--accent); }

        /* Main Content Area */
        .main { flex: 1; display: flex; flex-direction: column; min-width: 0; height: 100vh; }
        .topbar { height: 60px; background: #020617; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; padding: 0 20px; flex-shrink: 0; }
        .panel-container { flex: 1; position: relative; overflow: hidden; }
        
        /* Panels */
        .view-panel { position: absolute; top: 0; left: 0; width: 100%; height: 100%; display: none; flex-direction: column; }
        .view-panel.active { display: flex; }
        .panel-header { padding: 15px 20px; font-size: 1.1rem; font-weight: bold; border-bottom: 1px solid var(--border); flex-shrink: 0; background: #0f172a; }
        .content-area { flex: 1; overflow-y: auto; padding: 20px; }
        
        /* Chat Specific */
        #chatStream { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 15px; }
        .message-bubble { max-width: 85%; padding: 15px; border-radius: 8px; line-height: 1.6; font-size: 0.95rem; }
        .message-user { align-self: flex-end; background: var(--accent); color: white; }
        .message-agent { align-self: flex-start; background: var(--panel); border: 1px solid var(--border); width: 100%; }
        .agent-name { color: #60a5fa; font-weight: bold; margin-bottom: 8px; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.05em; }
        .input-footer { flex-shrink: 0; padding: 20px; background: #020617; border-top: 1px solid var(--border); display: flex; gap: 15px; align-items: center; }
        #chatInput { flex: 1; background: var(--panel); border: 1px solid var(--border); color: white; padding: 15px; border-radius: 8px; font-size: 1rem; outline: none; }
        #chatInput:focus { border-color: var(--accent); }
        #btnSend { background: var(--accent); color: white; border: none; padding: 0 25px; border-radius: 8px; font-weight: bold; cursor: pointer; height: 50px; }
        #btnSend:hover { background: #2563eb; }
        
        /* Forms & Buttons */
        .form-group { margin-bottom: 15px; }
        .form-group label { display: block; margin-bottom: 8px; color: #94a3b8; font-size: 0.9rem; }
        .form-group input, .form-group select, .form-group textarea { width: 100%; background: var(--panel); border: 1px solid var(--border); color: white; padding: 12px; border-radius: 6px; font-size: 1rem; outline: none; }
        .btn-primary { background: var(--accent); color: white; border: none; padding: 12px 24px; border-radius: 6px; font-weight: bold; cursor: pointer; }
        .btn-success { background: var(--success); color: white; border: none; padding: 12px 24px; border-radius: 6px; font-weight: bold; cursor: pointer; }
        
        /* Markdown Output */
        .output-box { background: var(--panel); border: 1px solid var(--border); padding: 20px; border-radius: 8px; line-height: 1.7; font-size: 1rem; margin-top: 15px; }
        .output-box h1, .output-box h2, .output-box h3 { color: #60a5fa; margin-top: 15px; margin-bottom: 10px; }
        .output-box p { margin-bottom: 12px; }
        .output-box ul, .output-box ol { margin-left: 20px; margin-bottom: 12px; }
        .output-box li { margin-bottom: 6px; }
        .output-box code { background: #000; padding: 2px 6px; border-radius: 4px; font-family: monospace; color: #a78bfa; }
        .output-box pre { background: #000; padding: 15px; border-radius: 6px; overflow-x: auto; margin-bottom: 15px; }
        
        /* Image Studio */
        #imgOutput img { max-width: 100%; border-radius: 8px; border: 1px solid var(--border); margin-top: 20px; display: block; }
    </style>
</head>
<body>

    <!-- Sidebar -->
    <div class="sidebar">
        <div class="sidebar-header">AI WORKSPACE OS</div>
        <div class="nav-item active" data-target="panel-chat">1. Interaction & Chat</div>
        <div class="nav-item" data-target="panel-debate">2. Discussion Stream</div>
        <div class="nav-item" data-target="panel-research">3. Research Agent</div>
        <div class="nav-item" data-target="panel-code">4. Coding Agent</div>
        <div class="nav-item" data-target="panel-computer">5. Computer Control</div>
        <div class="nav-item" data-target="panel-file">6. File & Document</div>
        <div class="nav-item" data-target="panel-image">7. Image Studio</div>
        <div class="nav-item" data-target="panel-video">8. Video Studio</div>
        <div class="nav-item" data-target="panel-audio">9. Audio Engine</div>
        <div class="nav-item" data-target="panel-business">10. Business & ERP</div>
        <div class="nav-item" data-target="panel-web">11. Web & Scraping</div>
        <div class="nav-item" data-target="panel-memory">12. Memory & Knowledge</div>
        <div class="nav-item" data-target="panel-tools">13. Tool Hub & Registry</div>
        <div class="nav-item" data-target="panel-logs">17. Real-Time Logs</div>
        <div class="nav-item" data-target="panel-devices">18. Device Registry</div>
    </div>

    <!-- Main Content -->
    <div class="main">
        <div class="topbar">
            <div style="font-weight:bold; color:#10b981;">● Connected</div>
            <div style="display:flex; gap:20px; font-size:0.9rem; color:#94a3b8;">
                <span>Autonomy: Level 1</span>
                <span>Methodology: Auto</span>
            </div>
        </div>

        <div class="panel-container">
            <!-- Chat Panel -->
            <div id="panel-chat" class="view-panel active">
                <div id="chatStream">
                    <div class="message-bubble message-agent">
                        <div class="agent-name">OrchestratorAgent</div>
                        Welcome to AI Workspace OS v5.0. All backend systems are operational. How can I assist you today?
                    </div>
                </div>
                <div class="input-footer">
                    <button id="chat-attach-btn" style="background:#334155; border:none; color:white; width:50px; height:50px; border-radius:8px; font-size:24px; cursor:pointer;">+</button>
                    <input type="text" id="chatInput" placeholder="Enter command or task... Press Enter to execute.">
                    <button id="btnSend">Execute</button>
                </div>
            </div>

            <!-- Research Panel -->
            <div id="panel-research" class="view-panel">
                <div class="panel-header">Deep Research & Synthesis Agent</div>
                <div class="content-area">
                    <div class="form-group">
                        <label>Research Topic:</label>
                        <input type="text" id="researchInput" value="audio dsp architecture">
                    </div>
                    <button class="btn-success" id="btnResearch">Execute Deep Research</button>
                    <div class="output-box" id="researchOutput">Waiting for input...</div>
                </div>
            </div>

            <!-- Debate Panel -->
            <div id="panel-debate" class="view-panel">
                <div class="panel-header">Multi-Agent Discussion Stream</div>
                <div class="content-area">
                    <div class="form-group">
                        <label>Topic / Subject:</label>
                        <input type="text" id="debateInput" value="audio dsp architecture">
                    </div>
                    <button class="btn-success" id="btnDebate">Start Agent Debate</button>
                    <div class="output-box" id="debateOutput">Waiting for input...</div>
                </div>
            </div>

            <!-- Image Studio -->
            <div id="panel-image" class="view-panel">
                <div class="panel-header">Generative Image Studio</div>
                <div class="content-area">
                    <div class="form-group">
                        <label>Prompt:</label>
                        <textarea id="imgPrompt" rows="3">spaceship</textarea>
                    </div>
                    <div style="display:flex; gap:20px;">
                        <div class="form-group" style="flex:1;">
                            <label>Style:</label>
                            <select id="imgStyle">
                                <option value="photorealistic">Photorealistic</option>
                                <option value="cyberpunk">Cyberpunk Neon</option>
                                <option value="anime">Anime / Vector</option>
                                <option value="3d_render">3D Render</option>
                                <option value="oil_painting">Oil Painting</option>
                            </select>
                        </div>
                        <div class="form-group" style="flex:1;">
                            <label>Aspect Ratio:</label>
                            <select id="imgRatio">
                                <option value="16:9">16:9 (Landscape)</option>
                                <option value="1:1">1:1 (Square)</option>
                                <option value="9:16">9:16 (Portrait)</option>
                            </select>
                        </div>
                    </div>
                    <button class="btn-success" id="btnGenerateImage">Render Image</button>
                    <div id="imgOutput"></div>
                </div>
            </div>

            <!-- Tool Hub -->
            <div id="panel-tools" class="view-panel">
                <div class="panel-header">Tool Hub & Registry</div>
                <div class="content-area">
                    <div class="form-group">
                        <label>Add Repository / Tool:</label>
                        <div style="display:flex; gap:10px;">
                            <input type="text" placeholder="https://github.com/user/repo" style="flex:1;">
                            <button class="btn-success">Add</button>
                            <button class="btn-primary" id="btnRefreshTools">Refresh</button>
                        </div>
                    </div>
                    <div class="output-box" id="toolHubList">Click Refresh to scan local tools directory.</div>
                </div>
            </div>

            <!-- Generic Output Panels (Computer, Video, Audio, Business, Web, Code) -->
            <div id="panel-computer" class="view-panel">
                <div class="panel-header">Computer Control & Diagnostics</div>
                <div class="content-area">
                    <div class="form-group"><label>Command:</label><input type="text" id="computerInput" value="dir C:\\AI_Workspace"></div>
                    <button class="btn-success" id="btnComputer">Execute System Command</button>
                    <div class="output-box" id="computerOutput">Waiting for command...</div>
                </div>
            </div>

            <div id="panel-code" class="view-panel">
                <div class="panel-header">Code Synthesis Agent</div>
                <div class="content-area">
                    <div class="form-group"><label>Task Specification:</label><input type="text" id="codeInput" value="FastAPI rate limiter middleware"></div>
                    <button class="btn-success" id="btnCode">Generate & Verify Code</button>
                    <div class="output-box" id="codeOutput">Waiting for input...</div>
                </div>
            </div>

            <div id="panel-video" class="view-panel">
                <div class="panel-header">AI Video Studio</div>
                <div class="content-area">
                    <div class="form-group"><label>Prompt:</label><input type="text" id="videoInput" value="Cinematic galaxy flythrough"></div>
                    <button class="btn-success" id="btnVideo">Generate Storyboard</button>
                    <div class="output-box" id="videoOutput">Waiting for input...</div>
                </div>
            </div>
            
            <div id="panel-audio" class="view-panel">
                <div class="panel-header">Audio Engine</div>
                <div class="content-area">
                    <div class="form-group"><label>Analysis Task:</label><input type="text" id="audioInput" value="Analyze low-pass filter"></div>
                    <button class="btn-success" id="btnAudio">Process Audio</button>
                    <div class="output-box" id="audioOutput">Waiting for input...</div>
                </div>
            </div>

            <div id="panel-web" class="view-panel">
                <div class="panel-header">Web Scraping & Data Extraction</div>
                <div class="content-area">
                    <div class="form-group"><label>Target URL:</label><input type="text" id="webInput" value="https://news.ycombinator.com"></div>
                    <button class="btn-success" id="btnWeb">Scrape Target URL</button>
                    <div class="output-box" id="webOutput">Waiting for input...</div>
                </div>
            </div>

            <div id="panel-business" class="view-panel">
                <div class="panel-header">Business Analytics & ERP</div>
                <div class="content-area">
                    <div class="form-group"><label>Analysis Task:</label><input type="text" id="businessInput" value="Quarterly ledger audit"></div>
                    <button class="btn-success" id="btnBusiness">Run Analysis</button>
                    <div class="output-box" id="businessOutput">Waiting for input...</div>
                </div>
            </div>

            <div id="panel-logs" class="view-panel">
                <div class="panel-header">Live Telemetry & Logs</div>
                <div class="content-area">
                    <button class="btn-primary" id="btnRefreshLogs" style="margin-bottom:15px;">Refresh Logs</button>
                    <div class="output-box" id="logsOutput">Waiting for input...</div>
                </div>
            </div>

            <div id="panel-devices" class="view-panel">
                <div class="panel-header">Topology & Device Registry</div>
                <div class="content-area">
                    <button class="btn-primary" id="btnInspectNodes" style="margin-bottom:15px;">Inspect Nodes</button>
                    <div class="output-box" id="devicesOutput">Waiting for input...</div>
                </div>
            </div>

        </div>
    </div>

    <!-- Master JavaScript -->
    <script>
    (function() {
        console.log("[WS v20] Engine Loaded");

        // 1. Navigation Logic
        document.querySelectorAll('.nav-item').forEach(item => {
            item.addEventListener('click', function() {
                document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
                document.querySelectorAll('.view-panel').forEach(p => p.classList.remove('active'));
                this.classList.add('active');
                document.getElementById(this.dataset.target).classList.add('active');
            });
        });

        // 2. Markdown Parser (Cleans LLM output and renders basic markdown)
        function parseMarkdown(text) {
            if (!text) return "";
            // Strip raw JSON wrapper if LLM hallucinated it
            if (text.trim().startsWith('{"status":"ok","output":"')) {
                try { text = JSON.parse(text).output; } catch(e) {}
            }
            let html = text
                .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
                .replace(/^### (.*$)/gim, '<h3>$1</h3>')
                .replace(/^## (.*$)/gim, '<h2>$1</h2>')
                .replace(/^# (.*$)/gim, '<h1>$1</h1>')
                .replace(/\\*\\*(.*?)\\*\\*/g, '<b>$1</b>')
                .replace(/\\*(.*?)\\*/g, '<i>$1</i>')
                .replace(/`([^`]+)`/g, '<code>$1</code>')
                .replace(/\\n\\n/g, '<br><br>')
                .replace(/\\n/g, '<br>');
            return html;
        }

        // 3. Universal API Caller
        function callAPI(endpoint, payload, outputId) {
            const out = document.getElementById(outputId);
            if (!out) return;
            out.innerHTML = '<span style="color:#60a5fa;">Processing... Please wait.</span>';
            
            fetch(endpoint, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'error') out.innerHTML = '<span style="color:#ef4444;">Error: ' + (data.output || data.msg) + '</span>';
                else out.innerHTML = parseMarkdown(data.output || "Completed.");
            })
            .catch(err => out.innerHTML = '<span style="color:#ef4444;">Network Error: ' + err + '</span>');
        }

        // 4. Chat & Upload Logic
        const chatStream = document.getElementById('chatStream');
        const chatInput = document.getElementById('chatInput');
        const btnSend = document.getElementById('btnSend');

        function appendChat(role, text) {
            const div = document.createElement('div');
            div.className = 'message-bubble ' + (role === 'user' ? 'message-user' : 'message-agent');
            div.innerHTML = role === 'agent' ? `<div class="agent-name">OrchestratorAgent</div>${parseMarkdown(text)}` : text;
            chatStream.appendChild(div);
            chatStream.scrollTop = chatStream.scrollHeight;
        }

        function sendChat() {
            const msg = chatInput.value.trim();
            if (!msg) return;
            appendChat('user', msg);
            chatInput.value = '';
            
            const loadId = 'load-' + Date.now();
            chatStream.innerHTML += `<div id="${loadId}" class="message-bubble message-agent"><div class="agent-name">OrchestratorAgent</div>Thinking...</div>`;
            chatStream.scrollTop = chatStream.scrollHeight;

            fetch('/api/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: msg}) })
            .then(res => res.json())
            .then(data => {
                document.getElementById(loadId).remove();
                appendChat('agent', data.output || "Error occurred.");
            });
        }

        btnSend.onclick = sendChat;
        chatInput.addEventListener('keypress', function(e) { if (e.key === 'Enter') sendChat(); });

        // Upload logic
        const fileUploader = document.createElement('input');
        fileUploader.type = 'file';
        fileUploader.style.display = 'none';
        document.body.appendChild(fileUploader);

        document.getElementById('chat-attach-btn').onclick = () => fileUploader.click();
        
        fileUploader.onchange = function(e) {
            const file = e.target.files[0];
            if (!file) return;
            
            const loadId = 'file-' + Date.now();
            chatStream.innerHTML += `<div id="${loadId}" class="message-bubble message-agent"><div class="agent-name">OrchestratorAgent</div>Uploading ${file.name}...</div>`;
            chatStream.scrollTop = chatStream.scrollHeight;

            const fd = new FormData();
            fd.append('file', file);
            
            fetch('/api/learn/file', { method: 'POST', body: fd })
            .then(res => res.json())
            .then(data => {
                document.getElementById(loadId).remove();
                if(data.status === 'ok') appendChat('agent', `✅ Indexed <b>${file.name}</b> (${data.chunks} chunks). Ready for questions.`);
                else appendChat('agent', `❌ Upload failed: ${data.msg}`);
            });
            fileUploader.value = ''; // Reset input
        };

        // 5. Bind Remaining Buttons
        document.getElementById('btnResearch').onclick = () => callAPI('/api/research', {topic: document.getElementById('researchInput').value}, 'researchOutput');
        document.getElementById('btnDebate').onclick = () => callAPI('/api/debate', {topic: document.getElementById('debateInput').value}, 'debateOutput');
        document.getElementById('btnVideo').onclick = () => callAPI('/api/video', {prompt: document.getElementById('videoInput').value}, 'videoOutput');
        document.getElementById('btnCode').onclick = () => callAPI('/api/code', {prompt: document.getElementById('codeInput').value}, 'codeOutput');
        document.getElementById('btnAudio').onclick = () => callAPI('/api/audio', {prompt: document.getElementById('audioInput').value}, 'audioOutput');
        document.getElementById('btnBusiness').onclick = () => callAPI('/api/business', {prompt: document.getElementById('businessInput').value}, 'businessOutput');
        document.getElementById('btnWeb').onclick = () => callAPI('/api/scrape', {url: document.getElementById('webInput').value}, 'webOutput');
        document.getElementById('btnComputer').onclick = () => callAPI('/api/computer', {command: document.getElementById('computerInput').value}, 'computerOutput');

        // Image Studio
        document.getElementById('btnGenerateImage').onclick = function() {
            const p = document.getElementById('imgPrompt').value;
            const s = document.getElementById('imgStyle').value;
            const r = document.getElementById('imgRatio').value;
            const out = document.getElementById('imgOutput');
            
            if (!p) return alert("Enter prompt");
            out.innerHTML = '<span style="color:#60a5fa;">Generating Image via AI (Flux)...</span>';
            
            fetch('/api/image', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: p, style: s, ratio: r}) })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'ok') out.innerHTML = `<img src="${data.image}" alt="${p}">`;
                else out.innerHTML = `<span style="color:red;">Error: ${data.error}</span>`;
            });
        };

        // Tool Hub
        document.getElementById('btnRefreshTools').onclick = function() {
            const out = document.getElementById('toolHubList');
            out.innerHTML = 'Scanning local tools directory...';
            fetch('/api/tools/scan').then(res => res.json()).then(data => {
                if (!data.tools || data.tools.length === 0) out.innerHTML = 'No local tools found. (Clone repos into the /tools folder to register them).';
                else out.innerHTML = data.tools.map(t => `<div>📦 ${t.name}</div>`).join('');
            });
        };

        // Logs
        document.getElementById('btnRefreshLogs').onclick = function() {
            const out = document.getElementById('logsOutput');
            fetch('/api/logs').then(res => res.json()).then(data => out.innerHTML = data.logs.join('<br>'));
        };

        // Devices
        document.getElementById('btnInspectNodes').onclick = function() {
            const out = document.getElementById('devicesOutput');
            fetch('/api/devices').then(res => res.json()).then(data => {
                out.innerHTML = `<b>OS:</b> ${data.os}<br><b>CPU Usage:</b> ${data.cpu}%<br><b>RAM Usage:</b> ${data.ram}%<br><b>Status:</b> ${data.status_text}`;
            });
        };

    })();
    </script>
</body>
</html>"""

HTML.write_text(html_content, encoding="utf-8")
print("  -> index.html completely rebuilt.")
print("\nDONE. Restart the server.")
