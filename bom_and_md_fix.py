from pathlib import Path
import ast, re, json, time, os

# ============================================================
# 1. Strip BOM from every .py file we care about
# ============================================================
def strip_bom(path):
    p = Path(path)
    if not p.exists(): return False
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        p.write_bytes(raw[3:])
        return True
    return False

for f in ["core/prompts/mode_manager.py", "core/llm/engine.py", "main.py"]:
    if strip_bom(f):
        print(f"[1] stripped BOM: {f}")

# ============================================================
# 2. Re-inject capability manifest + markdown rules in prompts
# ============================================================
mm = Path("core/prompts/mode_manager.py")
src = mm.read_bytes().decode("utf-8-sig")  # read stripping BOM
src = src.lstrip("\ufeff")  # belt-and-braces

MARKDOWN = (
    "\\n\\nFORMAT RULES:\\n"
    "- Answer in Markdown. Start with a short paragraph.\\n"
    "- Use ## or ### headings for sections.\\n"
    "- Use - or • bullets for lists.\\n"
    "- Use **bold** for key terms.\\n"
    "- Use ```lang ... ``` for code.\\n"
    "- Leave a blank line between paragraphs.\\n"
    "- NEVER output raw JSON. Always natural formatted prose."
)

CAPABILITY = (
    "\\n\\nYou ARE the AI Workspace OS, a local multi-panel platform with these built-in capabilities: "
    "Chat, Discussion Stream, Research Agent (local RAG + ChromaDB), Coding Agent (qwen2.5-coder), "
    "Computer Control (real subprocess), File & Document (convert TXT/PDF/DOCX/HTML/CSV/XLSX/images), "
    "Image Studio (text-to-image + Pillow editor), Video Studio (storyboard + FFmpeg editor), "
    "Audio Engine, Business & ERP, Web & Scraping, Memory & Knowledge (feed URLs), "
    "Tool Hub + Tool Registry (clone+register GitHub repos), Workflow & DAG, Security & OSINT, "
    "Permission Policy, Real-Time Logs, Device Registry, Settings, Help. "
    "SELF-UPGRADE: YES — paste any GitHub URL in Tool Registry and the workspace clones+registers it. "
    "Never recommend external tools (Adobe, Google Cloud, etc.) when a built-in panel exists."
)

def add_to_mode(text, key, suffix):
    pat = re.compile(r'"' + key + r'":\s*"((?:[^"\\\\]|\\\\.)*)"', re.DOTALL)
    def repl(m):
        body = m.group(1)
        if suffix[:30] in body:
            return m.group(0)
        return '"' + key + '": "' + body + suffix.replace('"', '\\"') + '"'
    return pat.sub(repl, text, count=1)

for k in ['auto','genius','skill_master','mental_block','clarity','phd',
          'mental_framework','brain_upgrade','code','research','debate']:
    src = add_to_mode(src, k, MARKDOWN)

src = add_to_mode(src, 'auto', CAPABILITY)

mm.write_text(src, encoding="utf-8")
ast.parse(src)
print("[2] mode_manager.py: markdown + capability manifest injected (BOM-free)")

# ============================================================
# 3. Repair tools.json if stale/empty (rebuild from disk)
# ============================================================
CATALOG = Path("catalog/registry/tools.json")
CATALOG.parent.mkdir(parents=True, exist_ok=True)

# Load existing
existing = {}
if CATALOG.exists():
    try:
        existing = json.loads(CATALOG.read_text(encoding="utf-8"))
    except Exception:
        existing = {}

# Scan ai_workspace/tools/ for clones
TOOLS_DIR = Path("ai_workspace/tools")
discovered = {}
if TOOLS_DIR.exists():
    for d in TOOLS_DIR.iterdir():
        if d.is_dir() and (d / ".git").exists():
            discovered[d.name] = {
                "name": d.name,
                "url": f"https://github.com/{d.name}/{d.name}",  # placeholder
                "path": str(d),
                "status": "cloned",
                "added": time.time()
            }

# Merge: existing takes precedence, then discovered fills gaps
merged = {**discovered, **existing}
CATALOG.write_text(json.dumps(merged, indent=2), encoding="utf-8")
print(f"[3] tools.json: {len(merged)} entries (existing={len(existing)}, discovered={len(discovered)})")

# ============================================================
# 4. Write markdown_renderer.js
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function renderMarkdown(md) {
    if (!md) return '';
    var text = String(md);
    var codeBlocks = [];

    // Fenced code blocks
    text = text.replace(/```([a-zA-Z0-9]*)\n([\s\S]*?)```/g, function(_, lang, code) {
      var idx = codeBlocks.length;
      codeBlocks.push('<pre class="ws-code"><code>' + esc(code) + '</code></pre>');
      return '\u0000C' + idx + '\u0000';
    });

    // Escape
    text = esc(text);

    // Headings
    text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+)$/gm,  '<h2>$1</h2>');
    text = text.replace(/^# (.+)$/gm,   '<h1>$1</h1>');

    // HR
    text = text.replace(/^---+$/gm, '<hr>');

    // Bold/italic
    text = text.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_\n]+)__/g,     '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');

    // Inline code
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    // Blockquote
    text = text.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');

    // Bullets (-, *, •)
    text = text.replace(/^\s*[-*•]\s+(.+)$/gm, '<li>$1</li>');

    // Numbered
    text = text.replace(/^\s*\d+[.)]\s+(.+)$/gm, '<li class="num">$1</li>');

    // Wrap lists
    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m) {
      return '<ol>' + m.replace(/<li class="num">/g, '<li>') + '</ol>';
    });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m) {
      return '<ul>' + m + '</ul>';
    });

    // Restore code blocks
    text = text.replace(/\u0000C(\d+)\u0000/g, function(_, i){ return codeBlocks[+i]; });

    // Paragraph wrap
    var blocks = text.split(/\n{2,}/);
    return blocks.map(function(b){
      var t = b.trim();
      if (!t) return '';
      if (/^<(h[1-6]|ul|ol|pre|blockquote|hr|p)\b/.test(t)) return t;
      return '<p>' + t.replace(/\n/g, '<br>') + '</p>';
    }).join('\n');
  }

  window.wsRenderMarkdown = renderMarkdown;

  function addStyles() {
    if (document.getElementById('ws-md-styles')) return;
    var s = document.createElement('style');
    s.id = 'ws-md-styles';
    s.textContent = [
      '.message-bubble h1, .output-box h1 { font-size: 1.4em; margin: 0.7em 0 0.4em; color: #e2e8f0; font-weight: 600; }',
      '.message-bubble h2, .output-box h2 { font-size: 1.2em; margin: 0.8em 0 0.4em; color: #e2e8f0; font-weight: 600; }',
      '.message-bubble h3, .output-box h3 { font-size: 1.05em; margin: 0.6em 0 0.3em; color: #cbd5e1; font-weight: 600; }',
      '.message-bubble p, .output-box p { margin: 0.6em 0; line-height: 1.65; }',
      '.message-bubble ul, .message-bubble ol, .output-box ul, .output-box ol { margin: 0.5em 0 0.5em 1.4em; padding: 0; }',
      '.message-bubble li, .output-box li { margin: 0.25em 0; line-height: 1.6; }',
      '.message-bubble strong, .output-box strong { color: #f1f5f9; font-weight: 600; }',
      '.message-bubble blockquote, .output-box blockquote { border-left: 3px solid #3b82f6; padding-left: 12px; margin: 0.6em 0; color: #cbd5e1; font-style: italic; }',
      '.message-bubble hr, .output-box hr { border: 0; border-top: 1px solid #334155; margin: 1em 0; }',
      '.ws-code { background: #0b1220; border: 1px solid #334155; border-radius: 8px; padding: 12px 14px; margin: 0.8em 0; overflow-x: auto; font-family: Consolas, monospace; font-size: 13px; line-height: 1.5; color: #e2e8f0; white-space: pre; }',
      '.ws-inline-code { background: #1e293b; color: #fbbf24; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 0.9em; }'
    ].join('\n');
    document.head.appendChild(s);
  }

  function renderBubbles() {
    var sel = '.message-bubble, .output-box, .result-box, .response-box, [class*="response"], [class*="result"], [class*="output"]';
    var n = 0;
    document.querySelectorAll(sel).forEach(function(b) {
      if (b.dataset.wsMdRendered) return;
      var holder = b.querySelector('.message-content, .bubble-text, .content') || b;
      var txt = holder.textContent || '';
      if (txt.trim().length < 20) return;
      if (holder.querySelector('h1,h2,h3,ul,ol,pre,blockquote,p')) return;
      if (txt.trim().indexOf('{"') === 0) return;
      try {
        holder.innerHTML = renderMarkdown(txt);
        b.dataset.wsMdRendered = '1';
        n++;
      } catch(e){}
    });
    if (n > 0) console.log('[md] rendered ' + n + ' bubble(s)');
  }

  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function(){ pending = null; try { renderBubbles(); } catch(e){} }, 400);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function(){
      setTimeout(schedule, 150);
      setTimeout(schedule, 800);
      setTimeout(schedule, 2000);
    });
    return p;
  };

  function boot() { addStyles(); schedule(); console.log('[WS] Markdown renderer active'); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[4] markdown_renderer.js written")

# ============================================================
# 5. Inject the script tag (idempotent, cache-busted)
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print(f"[5] index.html: injected markdown_renderer.js — panels={html.count('<div id=\"panel-\"')}")

# ============================================================
# 6. Sanity check main.py
# ============================================================
ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[6] main.py OK")

print("\nDONE — BOM stripped, markdown renderer added, catalog repaired.")
