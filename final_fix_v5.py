from pathlib import Path
import ast, re

# ============================================================
# 1. Give the LLM a "capability manifest" so it answers as the workspace
# ============================================================
mm = Path("core/prompts/mode_manager.py")
src = mm.read_text(encoding="utf-8")

MANIFEST = (
    "You ARE the AI Workspace OS - a multi-panel local AI platform, not a generic chatbot. "
    "You have these ACTUAL capabilities built into this exact workspace:\\n"
    "  • Interaction & Chat (this panel)\\n"
    "  • Multi-Agent Discussion Stream\\n"
    "  • Research Agent (uses local ChromaDB RAG with web ingestion)\\n"
    "  • Coding Agent (uses qwen2.5-coder:7b)\\n"
    "  • Computer Control (real subprocess execution on Windows)\\n"
    "  • File & Document (convert TXT/PDF/DOCX/HTML/CSV/XLSX/images)\\n"
    "  • Image Studio (Pollinations text-to-image + Pillow editor: crop/rotate/filter/brightness/contrast)\\n"
    "  • Video Studio (storyboard + FFmpeg trim/resize/subtitle when installed)\\n"
    "  • Audio Engine (DSP analysis, Whisper STT pending)\\n"
    "  • Business & ERP (LLM-driven analysis)\\n"
    "  • Web & Scraping (real HTTP + BeautifulSoup parsing)\\n"
    "  • Memory & Knowledge (ChromaDB vector store, feed any URL)\\n"
    "  • Tool Hub + Tool Registry (clone & register ANY GitHub repo)\\n"
    "  • Workflow & DAG (pipeline planner)\\n"
    "  • Security & OSINT (passive recon)\\n"
    "  • Permission Policy (autonomy levels)\\n"
    "  • Real-Time Logs (EventBus)\\n"
    "  • Device Registry (psutil telemetry)\\n"
    "  • Settings + Help\\n"
    "SELF-UPGRADATION: yes, the workspace CAN add new tools - use Tool Registry to paste a GitHub URL and it clones+registers automatically. "
    "You do NOT describe yourself as 'a fixed architecture'. You describe what THIS workspace actually does when asked. "
    "When asked about documents: mention the File & Document panel + /api/convert. "
    "When asked about web search: mention the Web & Scraping panel. "
    "NEVER recommend external tools (Adobe, Google Cloud, etc.) when the workspace has a built-in equivalent."
)

if "You ARE the AI Workspace OS" not in src:
    # Prepend to auto mode
    src = src.replace(
        '"auto": "You are a calm',
        '"auto": "' + MANIFEST + ' Now, in this mode, be calm',
        1
    )
    mm.write_text(src, encoding="utf-8")
    print("[1] mode_manager.py: added capability manifest")

# ============================================================
# 2. Improve web search: Wikipedia fallback + better snippets
# ============================================================
mp = Path("main.py")
msrc = mp.read_text(encoding="utf-8")

old_search = '''    if web_intent:
        import requests as _rq
        from bs4 import BeautifulSoup as _BS
        # Extract query after the intent keyword
        q = text
        for kw in ["search web for", "search the web for", "search online for",
                   "look up online", "find online", "google"]:
            if kw in tl:
                q = text[tl.index(kw) + len(kw):].strip(" :")
                break
        try:
            sr = _rq.get(
                "https://html.duckduckgo.com/html/?q=" + _rq.utils.quote(q),
                timeout=15, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"}
            )
            soup = _BS(sr.text, "html.parser")
            snippets = []
            for a in soup.select(".result__snippet")[:5]:
                snippets.append(a.get_text(" ", strip=True))
            if snippets:
                return {
                    "response": "Web results for '" + q + "':\\n\\n" + "\\n\\n".join("- " + s for s in snippets),
                    "result": "Web results for '" + q + "':\\n\\n" + "\\n\\n".join("- " + s for s in snippets),
                    "mode_used": "web",
                    "rag_context_used": False,
                    "web_search": True
                }
        except Exception as e:
            return {
                "response": "Web search failed: " + str(e),
                "result": "Web search failed: " + str(e),
                "mode_used": "web",
                "web_search": True
            }'''

new_search = '''    if web_intent:
        import requests as _rq
        from bs4 import BeautifulSoup as _BS
        # Extract query after the intent keyword
        q = text
        for kw in ["search web for", "search the web for", "search online for",
                   "look up online", "find online", "google"]:
            if kw in tl:
                q = text[tl.index(kw) + len(kw):].strip(" :")
                break
        if not q or q == text:
            q = text.replace("search web", "").replace("search the web", "").replace("web search", "").strip(" ?:")

        parts = []
        # Try Wikipedia first (accurate + concise)
        try:
            wiki = _rq.get(
                "https://en.wikipedia.org/api/rest_v1/page/summary/" + _rq.utils.quote(q.replace(" ", "_")),
                timeout=10, headers={"User-Agent": "AI-Workspace/5.0"}
            )
            if wiki.status_code == 200:
                wd = wiki.json()
                if wd.get("extract"):
                    parts.append("**Wikipedia: " + wd.get("title", q) + "**\\n" + wd["extract"])
                    if wd.get("content_urls", {}).get("desktop", {}).get("page"):
                        parts.append("Source: " + wd["content_urls"]["desktop"]["page"])
        except Exception:
            pass

        # DuckDuckGo snippets as secondary
        try:
            sr = _rq.get(
                "https://html.duckduckgo.com/html/?q=" + _rq.utils.quote(q),
                timeout=15, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"}
            )
            soup = _BS(sr.text, "html.parser")
            snips = [a.get_text(" ", strip=True) for a in soup.select(".result__snippet")[:4]]
            snips = [s for s in snips if "how to search" not in s.lower() and len(s) > 40][:3]
            if snips:
                parts.append("**Additional results:**\\n" + "\\n".join("• " + s for s in snips))
        except Exception:
            pass

        if parts:
            body = "Results for **" + q + "**:\\n\\n" + "\\n\\n".join(parts)
            return {"response": body, "result": body, "mode_used": "web", "web_search": True}
        return {
            "response": "No results found for '" + q + "'. Try a more specific query.",
            "result": "No results for '" + q + "'.",
            "mode_used": "web", "web_search": True
        }'''

if old_search in msrc:
    msrc = msrc.replace(old_search, new_search, 1)
    print("[2] main.py: web search upgraded with Wikipedia")
else:
    print("[2] SKIP: web search block already updated")

# ============================================================
# 3. /api/video — ensure response key matches what frontend reads
# ============================================================
pattern = re.compile(r'@app\.post\("/api/video"\)[\s\S]*?(?=\n@app\.)', re.MULTILINE)
new_video = '''@app.post("/api/video")
async def video_endpoint(payload: UniversalPayload):
    text = payload.get_text()
    if not text or text == "(empty message)":
        return {"response": "Provide a video topic.", "result": "empty", "storyboard": ""}
    response = await generate_response(
        user_input=f"Create a detailed shot-by-shot video storyboard for: {text}. Include timing, camera angles, and visual descriptions.",
        mode="auto"
    )
    return {
        "response": response, "result": response,
        "storyboard": response, "output": response, "text": response, "status": "ok"
    }
'''
new_msrc, n = pattern.subn(lambda m: new_video, msrc, count=1)
if n > 0:
    msrc = new_msrc
    print("[3] /api/video: multi-key response")
else:
    print("[3] SKIP: video endpoint not matched")

# ============================================================
# 4. Log every significant endpoint to EventBus
# ============================================================
LOG_MARKER = "# --- auto-eventbus logging ---"
if LOG_MARKER not in msrc:
    logger = '''

# --- auto-eventbus logging ---
def _eb_log(msg):
    try:
        from core.events.bus import event_bus
        event_bus.log(msg)
    except Exception:
        pass

@app.middleware("http")
async def _eb_middleware(request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in ("/api/logs", "/api/tools/catalog", "/api/tools/list", "/api/devices"):
        _eb_log(f"{request.method} {path}")
    return await call_next(request)
'''
    # Insert after FastAPI init
    marker = "app.add_middleware("
    idx = msrc.find(marker)
    if idx > 0:
        msrc = msrc[:idx] + logger.strip() + "\n\n" + msrc[idx:]
        print("[4] EventBus middleware added")
else:
    print("[4] SKIP: middleware already present")

# Save main.py
ast.parse(msrc)
mp.write_text(msrc, encoding="utf-8")
print("[4b] main.py syntax OK")

# ============================================================
# 5. Extend json_unwrapper to catch raw JSON in ANY element
# ============================================================
Path("ui/json_unwrapper.js").write_text(r'''(function() {
  'use strict';

  function extractFromJson(raw) {
    if (!raw) return null;
    var s = String(raw);
    if (s.indexOf('"response"') === -1 && s.indexOf('"result"') === -1) return null;
    var keys = ['response','result','report','code','output','storyboard','debate','text','message'];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      // Match "key":"..." allowing escaped quotes
      var re = new RegExp('"' + k + '"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"');
      var m = s.match(re);
      if (m && m[1] && m[1].length > 5) {
        try { return JSON.parse('"' + m[1] + '"'); }
        catch(e) { return m[1].replace(/\\n/g, '\n').replace(/\\"/g, '"'); }
      }
    }
    return null;
  }

  function unwrapAll() {
    // Grab every element that might hold text
    var candidates = document.querySelectorAll(
      'pre, code, div, span, p, td'
    );
    var count = 0;
    candidates.forEach(function(el) {
      if (el.dataset.wsUnwrapped) return;
      var txt = el.textContent || '';
      // Only look at elements whose text STARTS with {"response" or similar
      var trimmed = txt.trim();
      if (trimmed.length < 40) return;
      if (trimmed.indexOf('{"') === 0 && trimmed.indexOf('"response"') > 0) {
        var clean = extractFromJson(trimmed);
        if (clean) {
          el.textContent = clean;
          el.dataset.wsUnwrapped = '1';
          count++;
        }
      } else if (txt.indexOf('{"response"') > 0 && txt.indexOf('{"response"') < txt.length - 100) {
        // Embedded JSON within longer text - preserve the prefix
        var idx = txt.indexOf('{"response"');
        var prefix = txt.substring(0, idx).trim();
        var clean2 = extractFromJson(txt.substring(idx));
        if (clean2) {
          el.textContent = (prefix ? prefix + '\n\n' : '') + clean2;
          el.dataset.wsUnwrapped = '1';
          count++;
        }
      }
    });
    if (count > 0) console.log('[unwrap] cleaned ' + count + ' element(s)');
  }

  // Debounced - only run after DOM changes, never in a loop
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() {
      pending = null;
      try { unwrapAll(); } catch(e) { console.warn('[unwrap]', e); }
    }, 400);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() { setTimeout(schedule, 100); setTimeout(schedule, 800); });
    return p;
  };

  function boot() {
    setTimeout(schedule, 300);
    setTimeout(schedule, 1200);
    console.log('[WS] JSON unwrapper v4 active');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[5] json_unwrapper.js: v4 (catches ANY element, not just classes)")

print("\nDONE — 5 fixes applied")
