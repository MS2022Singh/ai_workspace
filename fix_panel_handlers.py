from pathlib import Path
import re, time

# ============================================================
# 1. Write panel-overrides.js — redefines every broken handler
# ============================================================
Path("ui/panel-overrides.js").write_text(r'''(function(){
'use strict';

function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function md(t){return (window.wsRenderMarkdown ? window.wsRenderMarkdown(t) : esc(t).replace(/\n/g,'<br>'));}

async function post(url, body){
  const r = await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  return r.json();
}
function card(inner, color){
  return '<div class="card"'+(color?' style="color:'+color+';"':'')+'>'+inner+'</div>';
}
function imgCard(dataUri, meta){
  return card(
    '<div class="card-title">'+esc(meta)+'</div>'+
    '<img src="'+dataUri+'" style="max-width:100%;max-height:560px;border-radius:8px;margin-top:10px;display:block;">'+
    '<div style="margin-top:10px;"><a href="'+dataUri+'" download="generated.png" style="color:#10b981;font-size:13px;">\u2b07\ufe0f Download</a></div>'
  );
}

// ---------- IMAGE ----------
window.runImage = async function(){
  const prompt = document.getElementById('imgPrompt').value;
  const style  = document.getElementById('imgStyle').value;
  const out    = document.getElementById('out-image');
  out.innerHTML = card('\u23f3 Rendering image (20-60s)...');
  try {
    const data = await post('/api/image', {prompt, style});
    const uri = data.image || data.result || '';
    if (uri.indexOf('data:image') === 0) {
      out.innerHTML = imgCard(uri, (data.style || style) + ' \u2014 seed ' + (data.seed || '?'));
    } else {
      out.innerHTML = card('Image failed: ' + esc(data.response || data.detail || 'unknown'), '#ef4444');
    }
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- VIDEO ----------
window.runVideo = async function(){
  const prompt = document.getElementById('vidPrompt').value;
  const out    = document.getElementById('out-video');
  out.innerHTML = card('\u23f3 Generating storyboard...');
  try {
    const data = await post('/api/video', {prompt});
    const text = data.storyboard || data.response || data.result || '(no output)';
    out.innerHTML = card('<div class="card-title">Storyboard Generator</div><div class="ws-md">' + md(text) + '</div>');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- AUDIO ----------
window.runAudio = async function(){
  const prompt = document.getElementById('audioPrompt').value;
  const out    = document.getElementById('out-audio');
  out.innerHTML = card('\u23f3 Processing audio...');
  try {
    const data = await post('/api/audio', {prompt});
    const text = data.response || data.result || 'Audio processed.';
    out.innerHTML = card('<div class="ws-md">' + md(text) + '</div>');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- BUSINESS ----------
window.runBusiness = async function(){
  const query = document.getElementById('bizQuery').value;
  const out   = document.getElementById('out-business');
  out.innerHTML = card('\u23f3 Analyzing...');
  try {
    const data = await post('/api/business', {query});
    const text = data.response || data.report || data.result || '';
    out.innerHTML = card('<div class="ws-md">' + md(text) + '</div>');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- SCRAPE ----------
window.runScrape = async function(){
  const url = document.getElementById('scrapeUrl').value;
  const out = document.getElementById('out-scrape');
  out.innerHTML = card('\u23f3 Scraping...');
  try {
    const data = await post('/api/scrape', {url, query: url});
    const text = data.preview || data.response || data.result || JSON.stringify(data);
    out.innerHTML = card('<div class="code-box" style="white-space:pre-wrap;">' + esc(text) + '</div>');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- MEMORY ----------
window.runMemory = async function(){
  const text_content = document.getElementById('memText').value;
  const out = document.getElementById('out-memory');
  out.innerHTML = card('\u23f3 Indexing...');
  try {
    const data = await post('/api/memory', {text_content, query: text_content});
    out.innerHTML = card('\u2714 ' + esc(data.response || data.message || 'Indexed successfully.'), '#10b981');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- WORKFLOW ----------
window.runWorkflow = async function(){
  const out = document.getElementById('out-workflow');
  out.innerHTML = card('\u23f3 Running workflow...');
  try {
    const data = await post('/api/workflow', {pipeline: 'default'});
    out.innerHTML = card('\u2714 ' + esc(data.response || data.message || 'Workflow complete.'), '#10b981');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- SECURITY ----------
window.runSecurity = async function(){
  const target = document.getElementById('secTarget').value;
  const out    = document.getElementById('out-security');
  out.innerHTML = card('\u23f3 Scanning...');
  try {
    const data = await post('/api/security', {target, query: target});
    out.innerHTML = card('\u2714 ' + esc(data.response || data.report || 'Security scan completed.'), '#10b981');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- DEBATE ----------
window.runDebate = async function(){
  const inputs = document.querySelectorAll('#panel-discussion input[type="text"]');
  const topic = (inputs[0] ? inputs[0].value : '') || 'general discussion';
  let out = document.getElementById('discussionOutput');
  if (!out) {
    out = document.createElement('div');
    out.id = 'discussionOutput';
    out.className = 'output-box';
    document.querySelector('#panel-discussion .content-area').appendChild(out);
  }
  out.innerHTML = '<div style="color:#94a3b8;">\u23f3 Agents are debating...</div>';
  try {
    const data = await post('/api/debate', {topic, query: topic, prompt: topic});
    const text = data.response || data.debate || data.result || '(no output)';
    out.innerHTML = '<div class="ws-md">' + md(text) + '</div>';
  } catch(e){ out.innerHTML = '<div style="color:#ef4444;">Error: ' + esc(e.message) + '</div>'; }
};

// ---------- RESEARCH ----------
window.runResearch = async function(){
  const inputs = document.querySelectorAll('#panel-research input[type="text"]');
  const topic = (inputs[0] ? inputs[0].value : '') || 'general';
  let out = document.getElementById('out-research');
  if (!out) {
    out = document.createElement('div');
    out.id = 'out-research';
    out.className = 'output-box';
    out.style.cssText = 'margin-top:16px;padding:14px;background:#0b1220;border-radius:8px;';
    document.querySelector('#panel-research .content-area').appendChild(out);
  }
  out.innerHTML = '<div style="color:#94a3b8;">\u23f3 Running deep research...</div>';
  try {
    const data = await post('/api/research', {topic, query: topic, prompt: topic});
    const text = data.report || data.response || data.result || '(no output)';
    out.innerHTML = '<div class="ws-md">' + md(text) + '</div>';
  } catch(e){ out.innerHTML = '<div style="color:#ef4444;">Error: ' + esc(e.message) + '</div>'; }
};

// ---------- CODING ----------
window.runCoding = async function(){
  const lang = (document.getElementById('codeLang') || {}).value || 'python';
  const spec = (document.getElementById('codeSpec') || {}).value || '';
  let out = document.getElementById('out-coding');
  if (!out) {
    out = document.createElement('div');
    out.id = 'out-coding';
    document.querySelector('#panel-coding .content-area').appendChild(out);
  }
  out.innerHTML = '<div style="color:#94a3b8;">\u23f3 Generating code...</div>';
  try {
    const data = await post('/api/code', {prompt: spec, language: lang});
    const text = data.code || data.response || data.result || '';
    out.innerHTML = '<pre class="ws-code"><code>' + esc(text) + '</code></pre>';
  } catch(e){ out.innerHTML = '<div style="color:#ef4444;">Error: ' + esc(e.message) + '</div>'; }
};

// ---------- TOOLS CATALOG ----------
window.loadToolsCatalog = async function(){
  const c = document.getElementById('toolsCatalogContainer');
  if (!c) return;
  c.innerHTML = '<em style="color:#94a3b8;">Loading...</em>';
  try {
    const r = await fetch('/api/tools/catalog');
    const data = await r.json();
    const tools = data.tools || [];
    if (!tools.length){ c.innerHTML = '<em>No tools registered. Add via Tool Registry.</em>'; return; }
    tools.sort((a,b)=>{
      const ac = a.status==='cloned'?0:1, bc = b.status==='cloned'?0:1;
      return ac - bc || String(a.name).localeCompare(String(b.name));
    });
    c.innerHTML = '<div style="max-height:55vh;overflow-y:auto;">' + tools.map(t => {
      const n = esc(t.name || ''); const s = t.status || 'unknown';
      const col = s === 'cloned' ? '#10b981' : '#f59e0b';
      return '<div style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">'+
             '<span>\U0001F9E9 <b>' + n + '</b></span>'+
             '<span style="color:' + col + ';font-size:12px;">' + s + '</span></div>';
    }).join('') + '</div>';
  } catch(e){ c.innerHTML = '<em style="color:#ef4444;">Error: ' + esc(e.message) + '</em>'; }
};

// ---------- EXEC TOOL ----------
window.execTool = async function(toolId){
  try {
    const data = await post('/api/tools/execute', {tool_id: toolId});
    alert('[TOOL] ' + (data.response || data.message || toolId + ' executed.'));
  } catch(e){ alert('Tool error: ' + e.message); }
};

// ---------- DEVICES ----------
window.fetchDevices = async function(){
  const out = document.getElementById('out-devices');
  if (!out) return;
  try {
    const r = await fetch('/api/devices');
    const d = await r.json();
    out.innerHTML = card('<div class="card-title">Node Telemetry</div>'+
      '<div>\u2022 CPU: '+(d.cpu_percent||'?')+'%</div>'+
      '<div>\u2022 RAM: '+(d.memory_percent||'?')+'%</div>'+
      '<div>\u2022 Status: '+esc(d.status||'online')+'</div>');
  } catch(e){ out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- PERMISSIONS ----------
window.runPermissions = async function(){
  const level = parseInt(document.getElementById('permLevel').value);
  const out   = document.getElementById('out-permissions');
  try {
    const data = await post('/api/permissions', {autonomy_level: level, allow_network: true, allow_file_write: true});
    const lbl = document.getElementById('autonomyLabel');
    if (lbl) lbl.innerText = 'Autonomy: Level ' + level;
    if (out) out.innerHTML = card('\u2714 ' + esc(data.response || data.message || 'Policy updated.'), '#10b981');
  } catch(e){ if (out) out.innerHTML = card('Error: ' + esc(e.message), '#ef4444'); }
};

// ---------- PATCH TOOL HUB: replace fake toggles with real tool list ----------
function patchToolHub(){
  const panel = document.getElementById('panel-tools');
  if (!panel) return;
  // Remove the fake static toggle card (has "Google Search API")
  panel.querySelectorAll('.card').forEach(card => {
    if (card.textContent.indexOf('Google Search API') > -1) {
      card.innerHTML = '<div class="card-title">Tool Catalog (live)</div>'+
        '<div style="color:#94a3b8;font-size:12px;margin-top:6px;">'+
        'All registered tools have on/off toggles in Panel 21 (Tool Registry). '+
        'This panel shows the live catalog.</div>';
    }
  });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(patchToolHub, 500));
else setTimeout(patchToolHub, 500);

console.log('[WS] panel-overrides.js loaded — all handlers corrected');
})();
''', encoding="utf-8")
print("[1] panel-overrides.js written (all 15 handlers fixed)")

# ============================================================
# 2. Inject into index.html (idempotent, cache-busted)
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/panel-overrides\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/panel-overrides.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print(f"[2] index.html: injected panel-overrides.js — panels={html.count('id=\"panel-\"')}")

print("\nDONE. Restart and hard-reload.")
