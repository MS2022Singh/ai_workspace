from pathlib import Path
import ast, re, time

# ============================================================
# 1. image_renderer.js — RESTRICT to #out-image only
# ============================================================
Path("ui/image_renderer.js").write_text(r'''(function() {
  'use strict';
  // Only touch #out-image and #panel-image — never any other panel.
  function renderInImagePanel() {
    var box = document.getElementById('out-image');
    if (!box) return;
    // Any text that is a base64 image URI?
    var txt = (box.textContent || '').trim();
    if (txt.indexOf('data:image/') === 0 && txt.length > 500) {
      var img = document.createElement('img');
      img.src = txt;
      img.style.cssText = 'max-width:100%;border-radius:8px;margin-top:10px;display:block;';
      box.innerHTML = '';
      box.appendChild(img);
      return;
    }
    // Also convert any <a> with data: href
    box.querySelectorAll('a[href^="data:image"]').forEach(function(a){
      if (box.dataset.wsImgRendered) return;
      var img = document.createElement('img');
      img.src = a.getAttribute('href');
      img.style.cssText = 'max-width:100%;border-radius:8px;margin-top:10px;display:block;';
      box.appendChild(img);
      box.dataset.wsImgRendered = '1';
    });
  }

  // Intercept image API responses (real-time injection into the image panel only)
  var _f = window.fetch;
  window.fetch = function() {
    var url = String(arguments[0] || '');
    var p = _f.apply(this, arguments);
    if (url.indexOf('/api/image') !== -1 || url.indexOf('/api/generate/image') !== -1) {
      p.then(function(res){
        return res.clone().json();
      }).then(function(d){
        if (!d || !d.image || d.image.indexOf('data:image') !== 0) return;
        var box = document.getElementById('out-image');
        if (!box) return;
        box.innerHTML = '<img src="'+d.image+'" style="max-width:100%;max-height:560px;border-radius:8px;display:block;">'+
          '<div style="margin-top:8px;"><a href="'+d.image+'" download="generated.png" style="color:#10b981;font-size:13px;">Download</a></div>';
      }).catch(function(){});
    }
    return p;
  };

  function boot() {
    setTimeout(renderInImagePanel, 800);
    setTimeout(renderInImagePanel, 2000);
    console.log('[WS] Image renderer v6 — restricted to #out-image');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[1] image_renderer.js: restricted to #out-image only")

# ============================================================
# 2. Remove duplicate "i" — delete help injector, keep panel-native
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove the help injector script
html = re.sub(
    r'<script id="ws-help-injector">[\s\S]*?</script>\s*',
    '',
    html
)
print("[2] Removed duplicate help injector")

# ============================================================
# 3. Intent routing in /api/chat — actually EXECUTE, not instruct
# ============================================================
mp = Path("main.py")
msrc = mp.read_text(encoding="utf-8")

# Add intent dispatcher BEFORE chat endpoint (as a helper function)
dispatcher = '''

# --- Intent dispatcher: turn chat into action ---
async def _dispatch_intent(text, mode="auto"):
    """
    If the user's chat message matches an action pattern, run it directly
    and return the result. Otherwise return None so normal LLM handles it.
    """
    t = (text or "").strip()
    tl = t.lower()

    # ---- Web search ----
    ws_prefixes = ["search web for ", "search the web for ", "search online for ",
                   "look up ", "google ", "web search for ", "find online ",
                   "search for "]
    for pref in ws_prefixes:
        if tl.startswith(pref):
            q = t[len(pref):].strip(" ?:.")
            if not q: q = t
            try:
                import requests as _rq
                from bs4 import BeautifulSoup as _BS
                parts = []
                # Wikipedia first
                try:
                    wk = _rq.get("https://en.wikipedia.org/api/rest_v1/page/summary/" +
                                 _rq.utils.quote(q.replace(" ", "_")),
                                 timeout=10, headers={"User-Agent": "AI-Workspace/5.0"})
                    if wk.status_code == 200:
                        wd = wk.json()
                        if wd.get("extract"):
                            parts.append("**" + wd.get("title", q) + "**\\n" + wd["extract"])
                            if wd.get("content_urls", {}).get("desktop", {}).get("page"):
                                parts.append("Source: " + wd["content_urls"]["desktop"]["page"])
                except Exception:
                    pass
                # DuckDuckGo snippets
                try:
                    dd = _rq.get("https://html.duckduckgo.com/html/?q=" + _rq.utils.quote(q),
                                 timeout=15, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"})
                    soup = _BS(dd.text, "html.parser")
                    snips = [a.get_text(" ", strip=True) for a in soup.select(".result__snippet")[:4]]
                    snips = [s for s in snips if len(s) > 40 and "how to search" not in s.lower()][:3]
                    if snips:
                        parts.append("**Additional results:**\\n" + "\\n".join("- " + s for s in snips))
                except Exception:
                    pass
                if parts:
                    body = "**Web results for: " + q + "**\\n\\n" + "\\n\\n".join(parts)
                    return {"response": body, "result": body, "intent": "web_search", "query": q}
                return {"response": "No results found for: " + q, "result": "no results", "intent": "web_search"}
            except Exception as e:
                return {"response": "Web search failed: " + str(e), "result": "error", "intent": "web_search"}

    # ---- Image generation ----
    img_prefixes = ["generate image of ", "generate an image of ", "create image of ",
                    "create an image of ", "draw ", "make an image of ", "make image of ",
                    "image of ", "generate image "]
    for pref in img_prefixes:
        if tl.startswith(pref):
            prompt = t[len(pref):].strip(" ?:.")
            if not prompt: prompt = t
            try:
                import requests as _rq, base64 as _b64, urllib.parse as _up, random as _rd
                seed = _rd.randint(1, 2_000_000)
                full = prompt + ", photorealistic, highly detailed, 8k"
                url = "https://image.pollinations.ai/prompt/" + _up.quote(full) + \\
                      f"?width=1024&height=1024&nologo=true&seed={seed}&model=flux"
                r = _rq.get(url, timeout=120)
                r.raise_for_status()
                data_uri = "data:image/png;base64," + _b64.b64encode(r.content).decode()
                return {"response": "Generated image for: " + prompt,
                        "result": data_uri, "image": data_uri,
                        "intent": "image_generation", "prompt": prompt, "seed": seed}
            except Exception as e:
                return {"response": "Image generation failed: " + str(e), "result": "error", "intent": "image_generation"}

    # ---- Research ----
    if tl.startswith("research ") or tl.startswith("deep research on ") or tl.startswith("research on "):
        topic = t.split(" ", 2)[-1] if tl.startswith("research ") else t
        return {"intent": "research", "topic": topic}

    # ---- Code generation ----
    code_prefixes = ["write code", "generate code", "write a function", "write a script",
                     "code for ", "write me a "]
    for pref in code_prefixes:
        if pref in tl:
            return {"intent": "code", "spec": t}

    return None


'''

if "_dispatch_intent" not in msrc:
    # Insert before the chat endpoint
    marker = '@app.post("/api/chat")'
    if marker in msrc:
        msrc = msrc.replace(marker, dispatcher + marker, 1)
        print("[3a] main.py: intent dispatcher added")
    else:
        print("[3a] WARNING: could not find /api/chat marker")

# Now modify the chat endpoint to check intent first
old_chat_body = '''    # --- Intent routing for web search ---
    tl = text.lower().strip()
    web_intent = any(k in tl for k in [
        "search web", "search the web", "look up online", "google ",
        "find online", "search online", "web search"
    ])'''

new_chat_body = '''    # --- Intent routing (dispatch action BEFORE calling LLM) ---
    dispatch = await _dispatch_intent(text, mode)
    if dispatch is not None:
        # If it already has a response, return it. Otherwise forward to the right endpoint.
        intent = dispatch.get("intent", "")
        if intent == "research":
            # Fake internal call to research endpoint
            from fastapi import Request
            topic = dispatch.get("topic", text)
            response = await generate_response(
                user_input=f"Write a PhD-level research report on: {topic}. Use ## headings, bullet points, references.",
                mode="phd", context=rag_context
            )
            return {"response": response, "result": response, "report": response,
                    "intent": "research", "mode_used": "phd", "rag_context_used": bool(rag_context)}
        if intent == "code":
            spec = dispatch.get("spec", text)
            response = await generate_response(
                user_input=f"Write clean, production-quality, well-commented code for: {spec}",
                mode="code", context=rag_context
            )
            return {"response": response, "result": response, "code": response,
                    "intent": "code", "mode_used": "code", "rag_context_used": bool(rag_context)}
        # Direct response (search/image)
        if "response" in dispatch:
            return dispatch

    # --- Legacy web-search intent (kept for compatibility) ---
    tl = text.lower().strip()
    web_intent = any(k in tl for k in [
        "search web", "search the web", "look up online", "google ",
        "find online", "search online", "web search"
    ])'''

if old_chat_body in msrc:
    msrc = msrc.replace(old_chat_body, new_chat_body, 1)
    print("[3b] main.py: chat endpoint now dispatches intent first")

mp.write_text(msrc, encoding="utf-8")
ast.parse(msrc)
print("[3c] main.py syntax OK")

# ============================================================
# 4. Merge Tool Hub into Tool Registry (single nav item)
# ============================================================
html = html.replace(
    '<li class="nav-item" data-target="panel-tools">🛠️ 13. Tool Hub</li>',
    ''
)
html = html.replace(
    '<li class="nav-item" data-target="panel-registry">🔧 21. Tool Registry</li>',
    '<li class="nav-item" data-target="panel-registry">🛠️ 13. Tool Hub &amp; Registry</li>'
)
html = html.replace(
    '<div class="panel-title">🔧 Tool Registry</div>',
    '<div class="panel-title">🛠️ Tool Hub &amp; Registry</div>'
)
print("[4] Merged Tool Hub + Tool Registry into single nav item")

# ============================================================
# 5. Add a prominent Upload / Add bar to the Chat panel
# ============================================================
chat_add_bar = '''
<div id="chat-attach-bar" style="display:flex;gap:8px;flex-wrap:wrap;padding:8px 20px 0 20px;">
  <input type="file" id="chatFileInput" style="display:none;" multiple>
  <button class="btn-action" onclick="document.getElementById('chatFileInput').click()"
          style="background:#1e40af;color:white;border:0;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:13px;">
    📎 Upload File
  </button>
  <button class="btn-action" onclick="chatAddUrl()"
          style="background:#334155;color:#e2e8f0;border:0;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:13px;">
    🔗 Add URL
  </button>
  <button class="btn-action" onclick="document.getElementById('chatInput').value=''"
          style="background:#334155;color:#e2e8f0;border:0;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:13px;">
    ✖ Clear Input
  </button>
</div>
<script>
document.getElementById('chatFileInput').addEventListener('change', async function(e){
  const files = e.target.files;
  if (!files.length) return;
  for (const f of files) {
    try {
      const txt = await f.text();
      const inp = document.getElementById('chatInput');
      inp.value = (inp.value || '') + "\\n--- FILE: " + f.name + " ---\\n" + txt.substring(0, 5000);
    } catch(err) { alert('Cannot read file: ' + f.name); }
  }
});
function chatAddUrl(){
  const u = prompt('Enter URL to feed into knowledge base:');
  if (!u) return;
  fetch('/api/memory', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({query: u, text_content: u})})
    .then(function(r){ return r.json(); })
    .then(function(d){ alert('URL submitted: ' + (d.response || d.result || 'ok')); })
    .catch(function(e){ alert('Failed: ' + e.message); });
}
</script>
'''

if 'id="chat-attach-bar"' not in html:
    # Insert right before the input-footer of chat panel
    idx = html.find('id="panel-chat"')
    if idx > 0:
        # Find the input-footer inside panel-chat
        footer_idx = html.find('<div class="input-footer">', idx)
        if footer_idx > 0:
            html = html[:footer_idx] + chat_add_bar + "\n                    " + html[footer_idx:]
            print("[5] Chat panel: Upload / Add URL bar added")

p.write_text(html, encoding="utf-8")
print(f"[6] index.html saved — panels={html.count('id=\"panel-\"')}")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[7] main.py OK")

print("\nDONE. Restart and hard-reload.")
