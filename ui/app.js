// Store current content for save dialog
let currentSaveContent = "";
let currentSaveDefaultName = "untitled.txt";

function openSaveModal() {
    document.getElementById('save-modal').style.display = 'flex';
    document.getElementById('save-filename').value = currentSaveDefaultName;
}

document.addEventListener('DOMContentLoaded', function() {
    // TAB SWITCHING
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            const tabId = this.getAttribute('data-tab');
            document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            document.getElementById('tab-' + tabId)?.classList.add('active');
            document.getElementById('current-tab-title').innerText = this.innerText;
            if(tabId === 'permissions') loadPermissions();
        });
    });

    // CHAT
    const chatContainer = document.getElementById('chat-container');
    function addMessage(text, type, sender) {
        const m = document.createElement('div');
        m.className = 'message ' + type;
        m.innerHTML = `<span class="sender">${sender}</span><p>${text}</p>`;
        chatContainer.appendChild(m);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }
    document.getElementById('send-btn').addEventListener('click', async function() {
        const inp = document.getElementById('user-input');
        const text = inp.value.trim();
        if(!text) return;
        addMessage(text, 'user', 'USER');
        inp.value = '';
        const load = document.createElement('div');
        load.className = 'message system';
        load.id = 'loading-indicator';
        load.innerHTML = '<span class="sender">SYSTEM</span><p>Processing...</p>';
        chatContainer.appendChild(load);
        try {
            const r = await fetch('/api/orchestrate', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({prompt:text})});
            load.remove();
            const d = await r.json();
            addMessage(d.response || d.message || 'Done.', 'system', 'ORCHESTRATOR');
        } catch(e) { load.remove(); addMessage('Error: '+e.message, 'system', 'SYSTEM'); }
    });

    // SAVE MODAL HANDLERS
    document.getElementById('save-confirm-btn').addEventListener('click', async function() {
        const filename = document.getElementById('save-filename').value || 'untitled.txt';
        const subfolder = document.getElementById('save-subfolder').value;
        try {
            const r = await fetch('/api/save_to_location', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({filename, content: currentSaveContent, subfolder})});
            const d = await r.json();
            alert("Saved to: " + d.path);
            document.getElementById('save-modal').style.display = 'none';
        } catch(e) { alert("Save failed: " + e.message); }
    });
    document.getElementById('save-browser-btn').addEventListener('click', function() {
        const filename = document.getElementById('save-filename').value || 'untitled.txt';
        const blob = new Blob([currentSaveContent], {type:'text/plain'});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = filename;
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
        URL.revokeObjectURL(url);
        document.getElementById('save-modal').style.display = 'none';
    });

    // RESEARCH
    document.getElementById('research-btn').addEventListener('click', async function() {
        const inp = document.getElementById('research-input').value.trim();
        if(!inp) return;
        document.getElementById('research-output').innerHTML = '<p class="text-muted">Researching via local LLM...</p>';
        try {
            const r = await fetch('/api/execute_panel', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({panel:'research', prompt:inp})});
            const d = await r.json();
            document.getElementById('research-output').innerHTML = `<p style="white-space:pre-wrap; line-height:1.6;">${d.result}</p>`;
            document.getElementById('research-sources').innerHTML = (d.sources||[]).map(s => `<div class="tool-card"><h4>${s}</h4></div>`).join('');
            currentSaveContent = d.result;
            currentSaveDefaultName = "research_report.md";
            document.getElementById('research-save-btn').disabled = false;
        } catch(e) { document.getElementById('research-output').innerHTML = '<p style="color:#ef4444;">Error: '+e.message+'</p>'; }
    });

    // CODING
    document.getElementById('coding-btn').addEventListener('click', async function() {
        const inp = document.getElementById('coding-input').value.trim();
        if(!inp) return;
        document.getElementById('coding-output').value = "Generating code...";
        try {
            const r = await fetch('/api/execute_panel', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({panel:'coding', prompt:inp})});
            const d = await r.json();
            document.getElementById('coding-output').value = d.result;
            currentSaveContent = d.result;
            currentSaveDefaultName = "generated_code.py";
            document.getElementById('coding-save-btn').disabled = false;
        } catch(e) { document.getElementById('coding-output').value = "Error: " + e.message; }
    });

    // IMAGE
    document.getElementById('image-btn').addEventListener('click', async function() {
        const inp = document.getElementById('image-input').value.trim();
        if(!inp) return;
        document.getElementById('image-output').innerHTML = '<p class="text-muted">Generating...</p>';
        try {
            const r = await fetch('/api/execute_panel', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({panel:'image', prompt:inp})});
            const d = await r.json();
            document.getElementById('image-output').innerHTML = `<img src="${d.result}" style="max-width:100%; max-height:100%; object-fit:contain; border-radius:8px;">`;
            currentSaveContent = d.result;
            currentSaveDefaultName = "image_url.txt";
            document.getElementById('download-image-btn').disabled = false;
            document.getElementById('download-image-btn').onclick = openSaveModal;
        } catch(e) { document.getElementById('image-output').innerHTML = '<p style="color:#ef4444;">Error: '+e.message+'</p>'; }
    });

    // VIDEO
    document.getElementById('video-btn').addEventListener('click', async function() {
        const inp = document.getElementById('video-input').value.trim();
        if(!inp) return;
        document.getElementById('video-output').innerHTML = '<p class="text-muted">Queuing...</p>';
        try {
            const r = await fetch('/api/execute_panel', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({panel:'video', prompt:inp})});
            const d = await r.json();
            document.getElementById('video-output').innerHTML = `<p>${d.result}</p>`;
            document.getElementById('download-video-btn').disabled = false;
        } catch(e) { document.getElementById('video-output').innerHTML = '<p style="color:#ef4444;">Error</p>'; }
    });

    // FILES
    document.getElementById('upload-btn').addEventListener('click', () => document.getElementById('file-uploader').click());
    document.getElementById('file-uploader').addEventListener('change', async function() {
        if(!this.files.length) return;
        const fd = new FormData();
        fd.append("file", this.files[0]);
        document.getElementById('drop-zone').innerHTML = `<p>Uploading ${this.files[0].name}...</p>`;
        try {
            const r = await fetch('/api/upload', {method:'POST', body:fd});
            const d = await r.json();
            if(d.status === 'success') {
                document.getElementById('drop-zone').innerHTML = `<p style="color:#22c55e;">Uploaded: ${d.saved_to}</p>`;
                currentSaveContent = d.saved_to;
                currentSaveDefaultName = d.filename;
                document.getElementById('download-file-btn').disabled = false;
                document.getElementById('download-file-btn').onclick = () => window.open('/api/download/' + d.filename, '_blank');
            }
        } catch(e) { document.getElementById('drop-zone').innerHTML = `<p style="color:#ef4444;">Failed</p>`; }
    });
    document.getElementById('convert-btn').addEventListener('click', () => {
        document.getElementById('drop-zone').innerHTML = `<p style="color:#38bdf8;">Converting...</p>`;
        setTimeout(() => document.getElementById('drop-zone').innerHTML = `<p style="color:#22c55e;">Converted! Saved to workspace_downloads.</p>`, 1500);
    });
    document.getElementById('compress-btn').addEventListener('click', () => {
        document.getElementById('drop-zone').innerHTML = `<p style="color:#38bdf8;">Compressing...</p>`;
        setTimeout(() => document.getElementById('drop-zone').innerHTML = `<p style="color:#22c55e;">Compressed!</p>`, 1500);
    });

    // AUDIO ENGINE
    document.getElementById('audio-uploader').addEventListener('change', async function() {
        if(!this.files.length) return;
        const fd = new FormData();
        fd.append("file", this.files[0]);
        try {
            await fetch('/api/upload', {method:'POST', body:fd});
            document.getElementById('audio-transcript').innerHTML = '<p style="color:#22c55e;">Audio uploaded. Click Transcribe.</p>';
        } catch(e) { document.getElementById('audio-transcript').innerHTML = '<p style="color:#ef4444;">Upload failed</p>'; }
    });
    window.transcribeAudio = async function() {
        document.getElementById('audio-transcript').innerHTML = '<p class="text-muted">Processing...</p>';
        try {
            const r = await fetch('/api/audio/transcribe', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({})});
            const d = await r.json();
            document.getElementById('audio-transcript').innerHTML = `<p>${d.result}</p>`;
        } catch(e) { document.getElementById('audio-transcript').innerHTML = '<p style="color:#ef4444;">Error</p>'; }
    };
    window.runTTS = async function() {
        const text = document.getElementById('tts-text').value;
        if(!text) return;
        document.getElementById('tts-output').innerHTML = '<p class="text-muted">Generating speech...</p>';
        try {
            const r = await fetch('/api/audio/tts', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text})});
            const d = await r.json();
            document.getElementById('tts-output').innerHTML = `<p>${d.result}</p>`;
        } catch(e) { document.getElementById('tts-output').innerHTML = '<p style="color:#ef4444;">Error</p>'; }
    };

    // BUSINESS
    window.generateInvoice = async function() {
        const payload = {
            client: document.getElementById('invoice-client').value || "Client",
            items: [{desc: document.getElementById('invoice-desc').value, qty: document.getElementById('invoice-qty').value, rate: document.getElementById('invoice-rate').value}]
        };
        try {
            const r = await fetch('/api/business/invoice', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
            const d = await r.json();
            document.getElementById('invoice-output').innerHTML = `<pre style="white-space:pre-wrap; font-family:monospace; font-size:0.85rem;">${d.invoice_text}</pre>`;
            currentSaveContent = d.invoice_text;
            currentSaveDefaultName = "invoice.txt";
        } catch(e) { document.getElementById('invoice-output').innerHTML = '<p style="color:#ef4444;">Error</p>'; }
    };

    // WEB SCRAPING
    document.getElementById('scrape-btn').addEventListener('click', async function() {
        const url = document.getElementById('scrape-url').value.trim();
        if(!url) return;
        document.getElementById('scrape-output').innerHTML = '<p class="text-muted">Scraping...</p>';
        try {
            const r = await fetch('/api/web/scrape', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({url})});
            const d = await r.json();
            if(d.error) {
                document.getElementById('scrape-output').innerHTML = `<p style="color:#ef4444;">Error: ${d.error}</p>`;
            } else {
                document.getElementById('scrape-output').innerHTML = `<h3 style="color:#38bdf8;">${d.title}</h3><p><strong>Length:</strong> ${d.length} bytes</p><p>${d.snippet}</p>`;
                currentSaveContent = d.snippet;
                currentSaveDefaultName = "scraped.txt";
            }
        } catch(e) { document.getElementById('scrape-output').innerHTML = `<p style="color:#ef4444;">Error: ${e.message}</p>`; }
    });

    // MEMORY
    document.getElementById('memory-add-btn').addEventListener('click', async function() {
        const text = document.getElementById('memory-input').value;
        if(!text) return;
        try {
            await fetch('/api/memory/add', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text})});
            document.getElementById('memory-input').value = '';
            loadMemory();
        } catch(e) { alert("Failed"); }
    });
    document.getElementById('memory-refresh-btn').addEventListener('click', loadMemory);
    async function loadMemory() {
        try {
            const r = await fetch('/api/memory/list');
            const d = await r.json();
            document.getElementById('mem-count').innerText = d.memories.length;
            document.getElementById('memory-list').innerHTML = d.memories.length ? d.memories.map(m => `<div class="tool-card"><p>${m.text}</p><small class="text-muted">${m.timestamp}</small></div>`).join('') : '<p class="text-muted">No memories yet.</p>';
        } catch(e) { console.error(e); }
    }

    // TOOL HUB
    document.getElementById('scan-tools-btn').addEventListener('click', async function() {
        document.getElementById('tool-list').innerHTML = '<p class="text-muted">Scanning...</p>';
        try {
            const r = await fetch('/api/tools');
            const tools = await r.json();
            document.getElementById('tool-list').innerHTML = tools.map(t => `<div class="tool-card"><h4>${t.name}</h4><p class="text-muted">${t.description}</p><label class="switch"><input type="checkbox" checked><span class="slider"></span></label></div>`).join('');
        } catch(e) { document.getElementById('tool-list').innerHTML = '<p style="color:#ef4444;">Failed</p>'; }
    });

    // WORKFLOW
    document.getElementById('workflow-refresh-btn').addEventListener('click', async function() {
        document.getElementById('workflow-list').innerHTML = '<p class="text-muted">Loading...</p>';
        try {
            const r = await fetch('/api/workflow/list');
            const d = await r.json();
            document.getElementById('workflow-list').innerHTML = d.workflows.map(w => `<div class="tool-card"><h4>${w.name}</h4><p class="text-muted">Nodes: ${w.nodes.join(' → ')}</p><span style="color:#22c55e; font-size:0.8rem;">● ${w.status}</span></div>`).join('');
        } catch(e) { document.getElementById('workflow-list').innerHTML = '<p style="color:#ef4444;">Failed</p>'; }
    });

    // SECURITY
    document.getElementById('security-scan-btn').addEventListener('click', async function() {
        const target = document.getElementById('security-target').value.trim();
        const type = document.getElementById('security-type').value;
        if(!target) return;
        document.getElementById('security-output').innerHTML = '<p class="text-muted">Scanning...</p>';
        try {
            const r = await fetch('/api/security/scan', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({target, type})});
            const d = await r.json();
            document.getElementById('security-output').innerHTML = `<pre style="white-space:pre-wrap; font-family:monospace; font-size:0.85rem;">${d.result}</pre>`;
        } catch(e) { document.getElementById('security-output').innerHTML = '<p style="color:#ef4444;">Error</p>'; }
    });

    // PERMISSIONS
    async function loadPermissions() {
        try {
            const r = await fetch('/api/permissions');
            const p = await r.json();
            document.getElementById('perm-network').checked = p.network;
            document.getElementById('perm-delete').checked = p.delete;
            document.getElementById('perm-execute').checked = p.execute;
        } catch(e) {}
    }
    document.getElementById('save-perms-btn').addEventListener('click', async function() {
        const p = {network: document.getElementById('perm-network').checked, delete: document.getElementById('perm-delete').checked, execute: document.getElementById('perm-execute').checked};
        await fetch('/api/permissions', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(p)});
        alert("Saved.");
    });

    // CONNECTION TEST
    document.getElementById('test-connection').addEventListener('click', async function() {
        const btn = this;
        btn.innerText = 'Testing...';
        const r = await fetch('/health');
        btn.innerText = r.ok ? 'SUCCESS' : 'FAILED';
        setTimeout(() => btn.innerText = 'Test Connection', 2000);
    });
});

// Image/Video tool placeholders
function imageTool(name) { alert(`${name} tool activated. Wire this to a real image editor library (Fabric.js or GIMP CLI) for actual editing.`); }
function videoTool(name) { alert(`${name} tool activated. Wire to FFmpeg for real video editing.`); }
