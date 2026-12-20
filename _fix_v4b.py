from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
HTML = ROOT / "ui" / "index.html"
MAIN = ROOT / "main.py"
html = HTML.read_text(encoding="utf-8")

NEW_STYLE = '''<style id="ws-final-layout">
.view-panel         { display: none  !important; }
.view-panel.active  { display: block !important; }
#panel-chat.active {
    display: flex !important;
    flex-direction: column !important;
    height: calc(100vh - 68px) !important;
    overflow: hidden !important;
}
#panel-chat .panel-header { flex-shrink: 0 !important; }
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
    flex-shrink: 0; width: 40px; height: 40px;
    background: #1e40af; color: #fff;
    border: 0; border-radius: 8px; cursor: pointer;
    font-size: 22px; font-weight: 600; line-height: 1; padding: 0;
}
#panel-chat #chat-attach-btn:hover { background: #2563eb; }
#panel-chat #chatInput { flex: 1 1 auto !important; min-width: 0; }
#panel-chat #btnSend   { flex-shrink: 0; }
.view-panel .content-area {
    max-height: calc(100vh - 140px) !important;
    overflow-y: auto !important;
    padding-bottom: 24px !important;
}
.panel-title .panel-help-icon {
    margin-left: 10px; cursor: pointer; opacity: 0.55; font-size: 14px;
}
#panel-image img, #panel-chat img {
    display: block; max-width: 100%; max-height: 60vh;
    border-radius: 8px; margin: 10px 0;
}
#ws-loader, .ws-loader-global { display: none !important; }
</style>'''

NEW_SCRIPT = r'''<script id="ws-final-clean">
(function(){
'use strict';
function ensureHelpIcons(){
    document.querySelectorAll('.panel-title').forEach(function(t){
        t.querySelectorAll('span').forEach(function(sp){
            var v=(sp.textContent||'').trim();
            if (v==='\u24D8'||v==='\u2139'||v==='i'||v==='') sp.remove();
        });
        if (t.dataset.wsHelp) return;
        t.dataset.wsHelp='1';
        var i=document.createElement('span');
        i.className='panel-help-icon';
        i.textContent='\u24D8';
        i.title='Click for help';
        i.onclick=function(){ alert('Panel: '+t.textContent.replace(/\u24D8/g,'').trim()); };
        t.appendChild(i);
    });
}
function killStuckSpinners(){
    document.querySelectorAll('div,span,p').forEach(function(el){
        if (el.children.length===0 && /Processing.*local model/i.test(el.textContent||'')) {
            el.style.display='none';
            var par=el.parentElement;
            if (par && /processing|spinner|loading/i.test(par.className||'')) par.style.display='none';
        }
    });
}
setInterval(killStuckSpinners,1500);
function addAgentBubble(h){
    var s=document.getElementById('chatStream'); if(!s) return;
    var m=document.createElement('div');
    m.className='message-bubble message-agent';
    m.innerHTML='<div class="agent-name">OrchestratorAgent:</div>'+h;
    s.appendChild(m);
    var ca=document.getElementById('chatContentArea');
    if(ca) ca.scrollTop=ca.scrollHeight;
}
var BIN=['docx','doc','xlsx','xls','pptx','ppt','pdf','zip','rar','7z','tar','gz',
'png','jpg','jpeg','gif','bmp','webp','tiff','ico','mp3','wav','ogg','flac','aac',
'mp4','mkv','mov','avi','webm','exe','dll','bin','iso','apk'];
function isBin(n){var p=String(n).toLowerCase().split('.');return p.length>1&&BIN.indexOf(p[p.length-1])!==-1;}
function uploadFile(f){
    if(isBin(f.name)){
        var fd=new FormData(); fd.append('file',f);
        addAgentBubble('Uploading <b>'+f.name+'</b> ('+(f.size/1024).toFixed(1)+' KB)\u2026');
        fetch('/api/learn/file',{method:'POST',body:fd})
            .then(function(r){return r.json();})
            .then(function(d){
                if(d&&d.status==='ok'){addAgentBubble('Indexed <b>'+f.name+'</b> \u00b7 chunks: '+(d.chunks||0)+' \u00b7 total: '+(d.total||0));}
                else{addAgentBubble('Upload failed: '+JSON.stringify(d));}
            }).catch(function(e){addAgentBubble('Upload error: '+e);});
    } else {
        var r=new FileReader();
        r.onload=function(ev){
            var inp=document.getElementById('chatInput'); if(!inp) return;
            inp.value=(inp.value||'')+'\n--- '+f.name+' ---\n'+String(ev.target.result).slice(0,8000);
            inp.focus();
        };
        r.readAsText(f);
    }
}
function wirePlusButton(){
    var btn=document.getElementById('chat-attach-btn');
    if(!btn||btn.dataset.wired) return;
    btn.dataset.wired='1';
    var fi=document.createElement('input');
    fi.type='file'; fi.multiple=true; fi.style.display='none';
    fi.onchange=function(e){
        for(var i=0;i<e.target.files.length;i++) uploadFile(e.target.files[i]);
        fi.value='';
    };
    document.body.appendChild(fi);
    var menu=null;
    btn.onclick=function(ev){
        ev.stopPropagation();
        if(menu){menu.remove();menu=null;return;}
        menu=document.createElement('div');
        menu.style.cssText='position:fixed;bottom:80px;left:24px;background:#0f172a;border:1px solid #334155;border-radius:10px;padding:6px;z-index:10000;box-shadow:0 20px 40px rgba(0,0,0,0.6);min-width:270px;';
        [
            {i:'\ud83d\udcce',t:'Upload File (auto-route)',a:function(){fi.click();}},
            {i:'\ud83d\udd17',t:'Learn from URL',a:function(){
                var u=prompt('URL to learn from:'); if(!u) return;
                addAgentBubble('Fetching '+u+' \u2026');
                fetch('/api/learn/url',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:u})})
                    .then(function(r){return r.json();})
                    .then(function(d){addAgentBubble('Learned <b>'+u+'</b> \u00b7 chunks: '+(d.chunks||0));})
                    .catch(function(e){addAgentBubble('Error: '+e);});
            }},
            {i:'\ud83d\uddbc\ufe0f',t:'Generate Image',a:function(){
                var p=prompt('Image prompt:'); if(!p) return;
                addAgentBubble('Generating image: '+p+' \u2026');
                fetch('/api/image',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:p,style:'photorealistic'})})
                    .then(function(r){return r.json();})
                    .then(function(d){
                        if(d&&d.image){
                            var m=document.createElement('div');
                            m.className='message-bubble message-agent';
                            m.innerHTML='<div class="agent-name">OrchestratorAgent:</div><img src="'+d.image+'" alt="generated">';
                            document.getElementById('chatStream').appendChild(m);
                        } else { addAgentBubble('Image response: '+JSON.stringify(d)); }
                    }).catch(function(e){addAgentBubble('Image error: '+e);});
            }},
            {i:'\ud83c\udf10',t:'Web Search',a:function(){
                var q=prompt('Search web for:'); if(!q) return;
                var inp=document.getElementById('chatInput'); if(inp) inp.value='search web for '+q;
                var b=document.getElementById('btnSend'); if(b) b.click();
            }},
            {i:'\ud83e\uddf9',t:'Clear Chat',a:function(){
                var s=document.getElementById('chatStream'); if(!s) return;
                s.innerHTML='<div class="message-bubble message-agent"><div class="agent-name">OrchestratorAgent:</div>Chat cleared. Ready for a new task.</div>';
            }}
        ].forEach(function(it){
            var el=document.createElement('div');
            el.style.cssText='padding:9px 14px;border-radius:6px;cursor:pointer;color:#e2e8f0;font-size:13px;';
            el.textContent=it.i+' '+it.t;
            el.onmouseover=function(){el.style.background='#1e293b';};
            el.onmouseout=function(){el.style.background='';};
            el.onclick=function(){menu.remove();menu=null;it.a();};
            menu.appendChild(el);
        });
        document.body.appendChild(menu);
    };
    document.addEventListener('click',function(){if(menu){menu.remove();menu=null;}});
}
function purgeBinaryBubbles(){
    var s=document.getElementById('chatStream'); if(!s) return;
    s.querySelectorAll('.message-bubble').forEach(function(m){
        var t=m.textContent||'';
        var bad=(t.match(/[\u0000-\u0008\u000E-\u001F]/g)||[]).length;
        if(bad>40 || /PK\x03\x04|Content_Types|word\/document\.xml/.test(t)) m.remove();
    });
}
function normalizeGreeting(){
    var s=document.getElementById('chatStream'); if(!s) return;
    if(s.querySelectorAll('.message-bubble').length===0){
        s.innerHTML='<div class="message-bubble message-agent"><div class="agent-name">OrchestratorAgent:</div>Welcome to AI Workspace OS v5.0. Use the + button to upload files (auto-routed), or type a task below.</div>';
    }
}
function boot(){ensureHelpIcons();wirePlusButton();purgeBinaryBubbles();normalizeGreeting();}
setTimeout(boot,300);
setTimeout(boot,1200);
setTimeout(boot,2500);
console.log('[WS] Fix v4b active');
})();
</script>'''

block = re.compile(r'<style id="ws-final-layout">[\s\S]*?</style>\s*', re.MULTILINE)
html = block.sub(lambda m: NEW_STYLE, html, count=1)
print("[1] style replaced (panel-chat.active scoped)")

scr = re.compile(r'<script id="ws-final-clean">[\s\S]*?</script>\s*', re.MULTILINE)
if scr.search(html):
    html = scr.sub(lambda m: NEW_SCRIPT, html, count=1)
    print("[2] script replaced (v4b)")
else:
    html = html.replace('</body>', NEW_SCRIPT + '\n</body>', 1)
    print("[2b] script inserted before </body>")

HTML.write_text(html, encoding="utf-8")
print("[3] index.html saved (panels=" + str(html.count('id="panel-')) + ")")

src = MAIN.read_text(encoding="utf-8-sig")
print("[4] /api/learn/file present? " + ("YES" if '/api/learn/file' in src else "NO"))
print("[4] /api/learn/url  present? " + ("YES" if '/api/learn/url'  in src else "NO"))
print("\nDONE.")
