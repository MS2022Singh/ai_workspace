from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"

print("[1] Patching Backend (main.py) for Research, Debate, and Uploads...")
src = MAIN.read_text(encoding="utf-8")

# 1. Ensure /api/debate works and returns output
debate_pattern = re.compile(r'@app\.post\("/api/debate"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware)')
new_debate = '''@app.post("/api/debate")
async def debate_agent(payload: dict):
    topic = payload.get("topic", "")
    from core.llm.engine import generate_response
    sys_prompt = "Simulate a panel of 3 experts (Architect, Performance, Consensus) debating the topic. Write their debate as a flowing transcript with long paragraphs."
    try:
        res = generate_response(topic, system_prompt=sys_prompt)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Debate Error: {str(e)}"}

'''
if debate_pattern.search(src):
    src = debate_pattern.sub(new_debate, src)

# 2. Ensure /api/learn/file exists for uploads
if '/api/learn/file' not in src:
    learn_file = '''@app.post("/api/learn/file")
async def learn_file_endpoint(file: UploadFile):
    import tempfile, os
    from core.rag.ingestor import ingest_file
    from core.rag.vector_store import add_document
    try:
        tmp = os.path.join(tempfile.gettempdir(), file.filename)
        with open(tmp, "wb") as f:
            f.write(await file.read())
        text, src_path = ingest_file(tmp)
        n = add_document(src_path, text, {"type": "file"})
        return {"status": "ok", "chunks": n}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

'''
    src += "\n" + learn_file

MAIN.write_text(src, encoding="utf-8")
print("  -> Backend endpoints patched.")

print("[2] Patching Frontend (index.html) CSS for Image Studio...")
html = HTML.read_text(encoding="utf-8")

# Fix the image stretching bug
css_fix = '''
<style id="ws-v9-fixes">
    #panel-image img, #chatStream img {
        max-width: 100% !important;
        max-height: 500px !important;
        object-fit: contain !important;
        border-radius: 8px;
        border: 1px solid #334155;
        margin-top: 10px;
    }
    .message-bubble { word-wrap: break-word; overflow-wrap: break-word; }
</style>
'''
if 'ws-v9-fixes' not in html:
    html = html.replace('</head>', css_fix + '\n</head>')

print("[3] Rewriting Tool Hub, Upload, and Discussion JavaScript...")

# We will inject a brand new, self-contained script at the end of the body
# to override the broken ones.
new_js = '''
<script id="ws-v9-master-js">
(function(){
    console.log("WS v9 Master JS Loaded");

    // ==========================================
    // FIX 1: FILE UPLOAD ROUTING
    // ==========================================
    var BIN_EXTS = ['docx','doc','xlsx','xls','pptx','ppt','pdf','zip','rar','7z','tar','gz','png','jpg','jpeg','gif','bmp','webp','mp3','wav','mp4','mkv','avi'];
    
    window.handleFileSelect = function(file) {
        if (!file) return;
        var ext = file.name.split('.').pop().toLowerCase();
        var isBinary = BIN_EXTS.includes(ext);
        
        var stream = document.getElementById('chatStream');
        var msgDiv = document.createElement('div');
        msgDiv.className = 'message-bubble message-agent';
        msgDiv.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> Uploading <b>' + file.name + '</b>...';
        if(stream) stream.appendChild(msgDiv);

        if (isBinary) {
            // Route binary files to backend for RAG indexing
            var formData = new FormData();
            formData.append('file', file);
            fetch('/api/learn/file', { method: 'POST', body: formData })
                .then(r => r.json())
                .then(data => {
                    msgDiv.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> Indexed <b>' + file.name + '</b>.<br><span style="color:#94a3b8;font-size:12px;">Ready. Describe what to do with this file below.</span>';
                })
                .catch(e => {
                    msgDiv.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> <span style="color:#ef4444;">Failed to index ' + file.name + ': ' + e + '</span>';
                });
        } else {
            // Route text files directly into the input box
            var reader = new FileReader();
            reader.onload = function(ev) {
                var inp = document.getElementById('chatInput');
                if (inp) {
                    inp.value += '\\n--- ' + file.name + ' ---\\n' + ev.target.result;
                    msgDiv.innerHTML = '<div class="agent-name">OrchestratorAgent:</div> Extracted text from <b>' + file.name + '</b>. Ready to execute.';
                }
            };
            reader.readAsText(file);
        }
    };

    // ==========================================
    // FIX 2: TOOL HUB (Panel 13)
    // ==========================================
    window.loadTools = function() {
        var container = document.getElementById('registry-list-container');
        if (!container) return;
        container.innerHTML = '<div style="color:#94a3b8; padding:10px;">Scanning local tools directory...</div>';
        
        fetch('/api/tools/scan')
            .then(r => r.json())
            .then(data => {
                var list = data.tools || [];
                var html = '';
                if (list.length === 0) {
                    html = '<div style="background:#1e293b; padding:15px; border-radius:8px; color:#cbd5e1;">No local tools found. Paste a GitHub URL above to auto-clone and register a tool.</div>';
                } else {
                    list.forEach(t => {
                        html += '<div style="background:#1e293b; padding:15px; margin-bottom:10px; border-radius:8px; border-left:4px solid #3b82f6;">';
                        html += '<b style="color:#60a5fa;">' + t.name + '</b><br>';
                        html += '<span style="font-size:12px; color:#cbd5e1;">' + (t.readme ? t.readme.substring(0,100)+'...' : 'No README') + '</span>';
                        html += '</div>';
                    });
                }
                container.innerHTML = html;
            })
            .catch(e => {
                container.innerHTML = '<div style="color:#ef4444; padding:10px;">Error loading tools: ' + e + '</div>';
            });
    };

    // ==========================================
    // FIX 3: DISCUSSION STREAM (Panel 2)
    // ==========================================
    window.startDebate = function() {
        var topic = document.getElementById('debateTopic').value;
        var out = document.getElementById('debateOutput');
        if (!topic || !out) return;
        
        out.innerHTML = '<div style="color:#60a5fa;">Agents are debating... (Local LLM may take 30-180 seconds).</div>';
        
        fetch('/api/debate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({topic: topic})
        })
        .then(r => r.json())
        .then(data => {
            if (data.status === 'error') {
                out.innerHTML = '<div style="color:#ef4444;">' + data.output + '</div>';
            } else {
                out.innerHTML = '<div style="white-space: pre-wrap;">' + data.output + '</div>';
            }
        })
        .catch(e => {
            out.innerHTML = '<div style="color:#ef4444;">Network Error: ' + e + '</div>';
        });
    };

    // Override the global click handler to fix the + menu
    document.addEventListener('click', function(e) {
        if (e.target && e.target.id === 'chat-attach-btn') {
            e.stopPropagation();
            var fi = document.getElementById('ws-master-file-input');
            if (!fi) {
                fi = document.createElement('input');
                fi.type = 'file';
                fi.id = 'ws-master-file-input';
                fi.style.display = 'none';
                fi.onchange = function(ev) { window.handleFileSelect(ev.target.files[0]); };
                document.body.appendChild(fi);
            }
            fi.click();
        }
    }, true); // Use capture phase to override old listeners

    // Auto-load tools when panel 13 is clicked
    setInterval(function(){
        var p13 = document.getElementById('panel-registry');
        if (p13 && p13.classList.contains('active') && !p13.dataset.loaded) {
            p13.dataset.loaded = 'true';
            window.loadTools();
        }
    }, 500);

})();
</script>
'''

# Remove old V9 if it exists, then append
html = re.sub(r'<script id="ws-v9-master-js">[\s\S]*?</script>', '', html)
html = html.replace('</body>', new_js + '\n</body>')

HTML.write_text(html, encoding="utf-8")
print("  -> Frontend JS completely rewritten.")
print("\\nDONE. Restart the server to apply fixes.")
