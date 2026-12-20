from pathlib import Path
import ast, re

p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# ============================================================
# 1. REMOVE every piece of junk I previously injected
# ============================================================
# Standalone upload bar (the one above the input)
html = re.sub(r'<div id="chat-attach-bar"[\s\S]*?(?=<div class="input-footer"|<div id="chatInputFooter")', '', html)

# Old fix scripts
for sid in ['ws-clean-fix', 'ws-help-injector', 'ws-image-style-fix', 'ws-loader-cleanup',
            'ws-chat-img-fix', 'ws-tool-inline', 'ws-tool-scripts']:
    html = re.sub(r'<script id="' + sid + r'">[\s\S]*?</script>\s*', '', html)

# Strip every injected ⓘ from panel titles (belt and braces)
html = re.sub(r'(<div class="panel-title">[^<]*?)\s*[\u24D8\u24D8\uFEFF\u200B\u2139]+', r'\1', html)
html = re.sub(r'(<div class="panel-title">[^<]*?)\s*&#9432;', r'\1', html)

print("[1] cleaned up old injections")

# ============================================================
# 2. FIX SIDEBAR NUMBERING
# ============================================================
# Remove old separate nav items
html = re.sub(r'<li class="nav-item" data-target="panel-tools">[^<]*</li>\s*', '', html)
html = re.sub(r'<li class="nav-item" data-target="panel-registry">[^<]*</li>\s*', '', html)

# Insert combined item at position 13 (after panel-memory, before panel-workflow)
old_mem_line = '<li class="nav-item" data-target="panel-memory">💾 12. Memory &amp; Knowledge</li>'
old_mem_line2 = '<li class="nav-item" data-target="panel-memory">💾 12. Memory & Knowledge</li>'
new_tools_line = old_mem_line + '\n                <li class="nav-item" data-target="panel-registry">🛠️ 13. Tool Hub &amp; Registry</li>'

if old_mem_line in html:
    html = html.replace(old_mem_line, new_tools_line, 1)
    print("[2] sidebar: inserted Tool Hub & Registry at position 13")
elif old_mem_line2 in html:
    html = html.replace(old_mem_line2, old_mem_line2 + '\n                <li class="nav-item" data-target="panel-registry">🛠️ 13. Tool Hub &amp; Registry</li>', 1)
    print("[2] sidebar: inserted Tool Hub & Registry at position 13")

# ============================================================
# 3. REWRITE the chat panel HTML cleanly
# ============================================================
chat_panel_pattern = re.compile(
    r'<div id="panel-chat"[\s\S]*?(?=<!-- 2\. Discussion Stream|<!--\s*2\.)',
    re.MULTILINE
)

chat_panel_new = '''<div id="panel-chat" class="view-panel active">
                <div class="panel-header">
                    <div class="panel-title">💬 Interaction &amp; Response Panel</div>
                </div>
                <div class="content-area" id="chatContentArea">
                    <div class="alert-bar">✓ AI WORKSPACE OS ONLINE: Multi-Agent Orchestrator operational.</div>
                    <div class="chat-stream" id="chatStream">
                        <div class="message-bubble message-agent">
                            <div class="agent-name">OrchestratorAgent:</div>
                            Welcome to AI Workspace OS v5.0. All tools, model routers, and memory vector stores are fully active. How can I assist you today?
                        </div>
                    </div>
                </div>
                <div class="input-footer" id="chatInputFooter">
                    <button id="chat-attach-btn" title="Attach / Actions">+</button>
                    <input type="text" class="command-input" id="chatInput" placeholder="Enter command or task... Press Enter to execute.">
                    <button class="btn-execute" id="btnSend">✈ Execute</button>
                </div>
            </div>

            '''

if chat_panel_pattern.search(html):
    html = chat_panel_pattern.sub(chat_panel_new, html, count=1)
    print("[3] chat panel HTML rebuilt cleanly")
else:
    print("[3] WARN: chat panel pattern not matched")

# ============================================================
# 4. REWRITE the tool registry panel to have proper output area
# ============================================================
# Rename the panel title
html = html.replace(
    '<div class="panel-title">🔧 Tool Registry</div>',
    '<div class="panel-title">🛠️ Tool Hub &amp; Registry</div>'
)

# ============================================================
# 5. CSS: layout + duplicate-i + fixed-footer fixes
# ============================================================
css = '''<style id="ws-final-layout">
/* --- Chat panel: flex column with pinned footer --- */
#panel-chat {
    display: flex !important;
    flex-direction: column !important;
    height: calc(100vh - 68px) !important;
    overflow: hidden !important;
}
#panel-chat .panel-header {
    flex-shrink: 0 !important;
}
#panel-chat .content-area,
#panel-chat #chatContentArea {
    flex: 1 1 auto !important;
    min-height: 0 !important;
    overflow-y: auto !important;
    padding-bottom: 20px !important;
}
#panel-chat .input-footer,
#panel-chat #chatInputFooter {
    flex-shrink: 0 !important;
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    padding: 12px 20px !important;
    background: #0b1220 !important;
    border-top: 1px solid #1e293b !important;
}
#panel-chat #chat-attach-btn {
    flex-shrink: 0;
    width: 40px;
    height: 40px;
    background: #1e40af;
    color: white;
    border: 0;
    border-radius: 8px;
    cursor: pointer;
    font-size: 22px;
    font-weight: 600;
    line-height: 1;
    padding: 0;
}
#panel-chat #chat-attach-btn:hover { background: #2563eb; }
#panel-chat #chatInput {
    flex: 1 1 auto !important;
    min-width: 0;
}
#panel-chat #btnSend {
    flex-shrink: 0;
}

/* --- Panel title: show only ONE 'i' at end --- */
.panel-title { position: relative; }
.panel-title .panel-help-icon {
    margin-left: 10px;
    cursor: pointer;
    opacity: 0.55;
    font-size: 14px;
}

/* --- Every other panel: scrollable content area --- */
.view-panel {
    min-height: auto !important;
    height: auto !important;
}
.view-panel .content-area {
    max-height: calc(100vh - 140px) !important;
    overflow-y: auto !important;
    padding-bottom: 24px !important;
}

/* --- Images inside any panel should never push header off --- */
#panel-image img,
#panel-chat img {
    display: block;
    max-width: 100%;
    max-height: 60vh;
    border-radius: 8px;
    margin: 10px 0;
}
</style>'''

html = re.sub(r'<style id="ws-final-layout">[\s\S]*?</style>\s*', '', html)
if '</head>' in html:
    html = html.replace('</head>', css + '\n</head>', 1)
    print("[4] CSS: chat flex layout + fixed footer + dedupe")

# ============================================================
# 6. Inject ONE clean script (chat + loader + single help icon)
# ============================================================
script = '''<script id="ws-final-clean">
(function(){
'use strict';

// ---------- ONE 'i' help icon per panel ----------
function ensureHelpIcons(){
    document.querySelectorAll('.panel-title').forEach(function(t){
        // Remove ALL previous children that look like icons
        t.querySelectorAll('span').forEach(function(sp){
            var txt = (sp.textContent || '').trim();
            if (txt === '\\u24D8' || txt === '\\u2139' || txt === 'i' || txt === '') sp.remove();
        });
        if (t.dataset.wsHelp) return;
        t.dataset.wsHelp = '1';
        var icon = document.createElement('span');
        icon.className = 'panel-help-icon';
        icon.textContent = '\\u24D8';
        icon.title = 'Click for panel help';
        icon.onclick = function(){
            var name = t.textContent.replace(/\\u24D8/g,'').trim();
            alert('PANEL: ' + name + '\\n\\n' +
                  'Standard controls: Upload, Add, Refresh, Save, Download, Copy,\\n' +
                  'Paste, Rename, Delete (with approval), Export, Share (with permission),\\n' +
                  'Version history, Restore, Preview, Drag & drop.\\n\\n' +
                  'Keyboard: Enter = execute, Esc = cancel, Ctrl+S = save, Ctrl+O = open,\\n' +
                  'Ctrl+Shift+S = save as, Ctrl+Z = undo, Ctrl+Y = redo, Ctrl+F = search,\\n' +
                  'F1 = help, Space = activate.');
        };
        t.appendChild(icon);
    });
}

// ---------- Loader: auto-remove after fetch completes ----------
var _f = window.fetch;
window.fetch = function(){
    var url = String(arguments[0] || '');
    var p = _f.apply(this, arguments);
    if (url.indexOf('/api/') !== -1) {
        p.then(function(){
            setTimeout(function(){
                var l = document.getElementById('ws-loader');
                if (l) l.remove();
                document.querySelectorAll('[class*="processing"]').forEach(function(el){
                    if ((el.textContent||'').indexOf('Processing') !== -1) el.remove();
                });
            }, 1200);
        }, function(){});
    }
    return p;
};

// ---------- Chat: intercept .image and render inline ----------
var _f2 = window.fetch;
window.fetch = function(){
    var url = String(arguments[0] || '');
    var p = _f2.apply(this, arguments);
    if (url.indexOf('/api/chat') !== -1 || url.indexOf('/api/image') !== -1) {
        p.then(function(res){
            return res.clone().json();
        }).then(function(d){
            if (!d || !d.image || d.image.indexOf('data:image') !== 0) return;
            var stream = document.getElementById('chatStream');
            if (!stream) return;
            var msg = document.createElement('div');
            msg.className = 'message-bubble message-agent';
            msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' +
                            '<img src="' + d.image + '" alt="generated">' +
                            (d.seed ? '<div style="font-size:12px;color:#94a3b8;margin-top:6px;">seed ' + d.seed + '</div>' : '');
            stream.appendChild(msg);
            // auto scroll to bottom
            var ca = document.getElementById('chatContentArea');
            if (ca) ca.scrollTop = ca.scrollHeight;
        }).catch(function(){});
    }
    return p;
};

// ---------- Chat: "+" menu with all actions ----------
function wirePlusButton(){
    var btn = document.getElementById('chat-attach-btn');
    if (!btn || btn.dataset.wired) return;
    btn.dataset.wired = '1';

    var fi = document.createElement('input');
    fi.type = 'file';
    fi.style.display = 'none';
    fi.multiple = true;
    fi.onchange = function(e){
        for (var i = 0; i < e.target.files.length; i++) {
            (function(f){
                var r = new FileReader();
                r.onload = function(ev){
                    var inp = document.getElementById('chatInput');
                    inp.value = (inp.value||'') + '\\n--- ' + f.name + ' ---\\n' + ev.target.result.substring(0,5000);
                };
                r.readAsText(f);
            })(e.target.files[i]);
        }
    };
    document.body.appendChild(fi);

    var menu = null;
    btn.onclick = function(ev){
        ev.stopPropagation();
        if (menu) { menu.remove(); menu = null; return; }
        menu = document.createElement('div');
        menu.id = 'chat-plus-menu';
        menu.style.cssText = 'position:fixed;bottom:80px;left:24px;background:#0f172a;border:1px solid #334155;border-radius:10px;padding:6px;z-index:10000;box-shadow:0 20px 40px rgba(0,0,0,0.6);min-width:250px;';
        [
            {i:'📎', t:'Upload File',        a:function(){ fi.click(); }},
            {i:'🔗', t:'Add URL to Memory',  a:function(){
                var u = prompt('Enter URL:');
                if (!u) return;
                fetch('/api/memory',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:u,text_content:u})})
                    .then(function(r){return r.json();})
                    .then(function(d){ addAgentBubble('URL submitted: ' + (d.response || d.result || 'ok')); });
            }},
            {i:'🖼️', t:'Generate Image',     a:function(){
                var pr = prompt('Image prompt:');
                if (!pr) return;
                fetch('/api/image',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:pr,style:'photorealistic'})})
                    .then(function(r){return r.json();})
                    .then(function(d){
                        if (d.image) {
                            var msg = document.createElement('div');
                            msg.className = 'message-bubble message-agent';
                            msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div><img src="'+d.image+'" alt="generated">';
                            document.getElementById('chatStream').appendChild(msg);
                        }
                    });
            }},
            {i:'🌐', t:'Web Search',         a:function(){
                var q = prompt('Search web for:');
                if (!q) return;
                document.getElementById('chatInput').value = 'search web for ' + q;
                document.getElementById('btnSend').click();
            }},
            {i:'✖', t:'Clear Chat',          a:function(){
                var s = document.getElementById('chatStream');
                if (s) s.innerHTML = '';
            }}
        ].forEach(function(it){
            var el = document.createElement('div');
            el.style.cssText = 'padding:9px 14px;border-radius:6px;cursor:pointer;color:#e2e8f0;font-size:13px;';
            el.textContent = it.i + ' ' + it.t;
            el.onmouseover = function(){ el.style.background = '#1e293b'; };
            el.onmouseout = function(){ el.style.background = ''; };
            el.onclick = function(){ menu.remove(); menu = null; it.a(); };
            menu.appendChild(el);
        });
        document.body.appendChild(menu);
    };
    document.addEventListener('click', function(){
        if (menu) { menu.remove(); menu = null; }
    });
}

function addAgentBubble(text){
    var s = document.getElementById('chatStream');
    if (!s) return;
    var msg = document.createElement('div');
    msg.className = 'message-bubble message-agent';
    msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' + text;
    s.appendChild(msg);
}

// ---------- Boot: run every 800ms for first 5 seconds ----------
function boot(){
    ensureHelpIcons();
    wirePlusButton();
}
setTimeout(boot, 300);
setTimeout(boot, 1200);
setTimeout(boot, 2500);
setTimeout(boot, 5000);

console.log('[WS] Final clean script active');
})();
</script>'''

if 'ws-final-clean' not in html:
    html = html.replace('</body>', script + '\n</body>', 1)
    print("[5] index.html: final clean script injected")

# ============================================================
# 7. Backend: strengthen system prompt for higher-quality answers
# ============================================================
mm = Path("core/prompts/mode_manager.py")
msrc = mm.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

# Replace with a tighter, more detailed prompt
if 'Be concise but complete' not in msrc:
    msrc = msrc.replace(
        '"auto": "You are a calm',
        '"auto": "Be concise but complete. Answer as a senior expert would. Use clean Markdown: ## headings, - bullets, **bold**, ```code fences. Never repeat the same phrase twice. Answer in 2-4 well-structured paragraphs or a headed list, then stop. You are a calm',
        1
    )
    mm.write_text(msrc, encoding="utf-8")
    ast.parse(msrc)
    print("[6] mode_manager.py: stronger answer-quality prompt")

# ============================================================
# 8. Save and verify
# ============================================================
p.write_text(html, encoding="utf-8")
print(f"[7] index.html saved — panels={html.count('id=\"panel-\"')}")
print(f"[7b] nav items={html.count('class=\"nav-item\"')}")
print(f"[7c] panel-titles={html.count('class=\"panel-title\"')}")
print(f"[7d] injected scripts={html.count('id=\"ws-final-clean\"')}")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[8] main.py OK")

print("\nDONE. Restart, hard-reload, then verify.")
