from pathlib import Path
import ast, re, time

# ============================================================
# 1. engine.py — patch with CORRECT syntax (uses = not :)
# ============================================================
e = Path("core/llm/engine.py")
src = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

if "frequency_penalty" not in src:
    # Replace the exact block we saw in the diagnostic
    old_block = '''            timeout=180,
            temperature=0.7,
            max_tokens=MAX_TOKENS,
        )'''
    new_block = '''            timeout=300,
            temperature=0.7,
            max_tokens=min(MAX_TOKENS, 1500),
            frequency_penalty=0.5,
            presence_penalty=0.3,
        )'''
    if old_block in src:
        src = src.replace(old_block, new_block, 1)
        e.write_text(src, encoding="utf-8")
        print("[1] engine.py: anti-loop params added (frequency_penalty, capped max_tokens)")
    else:
        print("[1] WARNING: block pattern not found — inspect lines 47-58 of engine.py")
else:
    print("[1] SKIP: already has frequency_penalty")

ast.parse(src)
print("[1b] engine.py syntax OK")

# ============================================================
# 2. Strip the anti-loop bloat from mode_manager (keep it short)
# ============================================================
mm = Path("core/prompts/mode_manager.py")
msrc = mm.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

# Remove the giant STRICT FORMAT / CRITICAL blocks I injected earlier
msrc = re.sub(r'\\n\\nSTRICT FORMAT[^"]*?(?=")', '', msrc)
msrc = re.sub(r'\\n\\nCRITICAL: Do NOT repeat[^"]*?(?=")', '', msrc)
msrc = re.sub(r'\\n\\nFORMAT RULES:[^"]*?(?=")', '', msrc)
msrc = re.sub(r'\\n\\nOUTPUT FORMAT[^"]*?(?=")', '', msrc)
msrc = re.sub(r'\\n\\nYou ARE the AI Workspace OS[^"]*?(?=")', '', msrc)

# Re-add ONE short instruction per mode
SHORT = (
    "\\n\\nAnswer using Markdown formatting: ## for sections, - for bullets, **bold** for emphasis. "
    "Never repeat the same phrase twice. When done, stop."
)

def add_short(text):
    for key in ['auto','genius','skill_master','mental_block','clarity','phd',
                'mental_framework','brain_upgrade','code','research','debate']:
        pat = re.compile(r'"' + key + r'":\s*"((?:[^"\\\\]|\\\\.)*)"', re.DOTALL)
        def repl(m):
            body = m.group(1)
            if 'Answer using Markdown' in body: return m.group(0)
            # Truncate existing body if it's grown too large from previous injections
            if len(body) > 800:
                body = body[:800]
            return '"' + key + '": "' + body + SHORT.replace('"', '\\"') + '"'
        text = pat.sub(repl, text, count=1)
    return text

msrc = add_short(msrc)
mm.write_text(msrc, encoding="utf-8")
ast.parse(msrc)
print("[2] mode_manager.py: cleaned to short markdown instruction (BOM-free)")

# ============================================================
# 3. markdown_renderer.js — TARGET ONLY INDIVIDUAL BUBBLES
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  // ---------- Convert Markdown → HTML ----------
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function renderMarkdown(md) {
    if (!md) return '';
    var text = String(md);
    var codeBlocks = [];

    // Fenced code
    text = text.replace(/```([a-zA-Z0-9]*)\n?([\s\S]*?)```/g, function(_, lang, code) {
      var idx = codeBlocks.length;
      codeBlocks.push('<pre class="ws-code"><code>' + esc(code.replace(/^\n/, '')) + '</code></pre>');
      return '\u0000C' + idx + '\u0000';
    });

    // Normalize: ensure ## has space and newline before
    text = text.replace(/(#{1,6})([^\s#\n])/g, '$1 $2');
    text = text.replace(/([^\n])(#{1,6}\s)/g, '$1\n\n$2');
    // Split "## HeadingText body..." — break after short heading-like runs
    text = text.replace(/(#{1,6} [A-Z][A-Za-z0-9 \-&:]{2,50}?)\s+([A-Z][a-z])/g, '$1\n\n$2');

    // Escape
    text = esc(text);

    // Headings
    text = text.replace(/^### (.+?)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+?)$/gm,  '<h2>$1</h2>');
    text = text.replace(/^# (.+?)$/gm,   '<h1>$1</h1>');

    // HR
    text = text.replace(/^---+$/gm, '<hr>');

    // Bold / italic
    text = text.replace(/\*\*([^*\n]{1,200}?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_\n]{1,200}?)__/g, '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]{1,200}?)\*(?!\*)/g, '$1<em>$2</em>');

    // Inline code
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    // Bullets (- • *)
    text = text.replace(/^\s*[-•*]\s+(.+)$/gm, '<li>$1</li>');
    // Numbers
    text = text.replace(/^\s*\d+[.)]\s+(.+)$/gm, '<li class="num">$1</li>');

    // Wrap lists
    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m){
      return '<ol>' + m.replace(/<li class="num">/g, '<li>') + '</ol>';
    });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m){
      return '<ul>' + m + '</ul>';
    });

    // Restore code
    text = text.replace(/\u0000C(\d+)\u0000/g, function(_, i){ return codeBlocks[+i]; });

    // Paragraphs
    return text.split(/\n{2,}/).map(function(b){
      var t = b.trim();
      if (!t) return '';
      if (/^<(h[1-6]|ul|ol|pre|blockquote|hr|p)\b/.test(t)) return t;
      return '<p>' + t.replace(/\n/g, '<br>') + '</p>';
    }).join('\n');
  }

  window.wsRenderMarkdown = renderMarkdown;

  // ---------- Styles ----------
  function addStyles() {
    if (document.getElementById('ws-md-styles')) return;
    var s = document.createElement('style');
    s.id = 'ws-md-styles';
    s.textContent = [
      '.ws-md h1 { font-size: 1.5em; margin: 1em 0 0.5em; color: #f1f5f9; font-weight: 700; border-bottom: 1px solid #334155; padding-bottom: 8px; }',
      '.ws-md h2 { font-size: 1.2em; margin: 1em 0 0.5em; color: #e2e8f0; font-weight: 600; }',
      '.ws-md h3 { font-size: 1.05em; margin: 0.8em 0 0.4em; color: #cbd5e1; font-weight: 600; }',
      '.ws-md p { margin: 0.7em 0; line-height: 1.7; color: #cbd5e1; }',
      '.ws-md ul, .ws-md ol { margin: 0.6em 0 0.6em 1.5em; padding: 0; }',
      '.ws-md li { margin: 0.3em 0; line-height: 1.65; color: #cbd5e1; }',
      '.ws-md strong { color: #f1f5f9; font-weight: 700; }',
      '.ws-md pre.ws-code { background: #0b1220; border: 1px solid #334155; border-radius: 8px; padding: 12px 14px; margin: 0.8em 0; overflow-x: auto; font-family: Consolas, monospace; font-size: 13px; line-height: 1.55; color: #e2e8f0; white-space: pre; }',
      '.ws-md code.ws-inline-code { background: #1e293b; color: #fbbf24; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 0.9em; }',
      '.message-bubble .ws-md { margin-top: 6px; }',
      '.message-bubble .ws-md > *:first-child { margin-top: 0; }'
    ].join('\n');
    document.head.appendChild(s);
  }

  // ---------- Render ONLY the individual chat bubbles ----------
  function renderBubbles() {
    // Target ONLY direct children of #chatStream — never the container itself
    var stream = document.getElementById('chatStream');
    if (!stream) return;
    var bubbles = stream.querySelectorAll(':scope > .message-bubble');
    var count = 0;
    bubbles.forEach(function(b) {
      if (b.dataset.wsMdRendered) return;
      // Skip the agent-name line and just take the text content
      var agentLine = b.querySelector('.agent-name');
      var agentName = agentLine ? agentLine.textContent : '';
      // Only render if content is long enough to have markdown
      var fullText = b.textContent || '';
      if (fullText.trim().length < 30) return;
      // Skip if already has HTML structure (headers/lists)
      if (b.querySelector('h1,h2,h3,ul,ol,pre.ws-code')) return;
      // Skip pure JSON
      if (fullText.trim().startsWith('{"')) return;

      // Strip the agent-name prefix from the render body, keep it separate
      var body = fullText.replace(agentName, '').trim();
      if (!body) return;

      try {
        var rendered = renderMarkdown(body);
        b.innerHTML =
          (agentName ? '<div class="agent-name">' + agentName + '</div>' : '') +
          '<div class="ws-md">' + rendered + '</div>';
        b.dataset.wsMdRendered = '1';
        count++;
      } catch(e) { console.warn('[md render]', e); }
    });
    if (count > 0) console.log('[md] rendered ' + count + ' bubble(s)');
  }

  // ---------- Also render Research/Business/etc output blocks ----------
  function renderOtherOutputs() {
    var sels = [
      '.output-box', '.result-box', '.response-box',
      '#panel-research .content-area > div:not(.card):not(.panel-header):not(.alert-bar)',
      '#panel-business .content-area > div:not(.card):not(.panel-header):not(.alert-bar)',
      '#panel-scrape .content-area > div:not(.card):not(.panel-header):not(.alert-bar)',
      '#panel-coding .content-area > div:not(.card):not(.panel-header):not(.alert-bar)'
    ];
    sels.forEach(function(sel) {
      document.querySelectorAll(sel).forEach(function(el) {
        if (el.dataset.wsMdRendered) return;
        if (el.classList && el.classList.contains('card')) return;
        var t = (el.textContent || '').trim();
        if (t.length < 30) return;
        if (el.querySelector('h1,h2,h3,ul,ol,pre.ws-code,blockquote')) return;
        if (t.startsWith('{"')) return;
        if (t.indexOf('##') === -1 && t.indexOf('**') === -1 && t.indexOf('```') === -1) return;
        try {
          el.innerHTML = '<div class="ws-md">' + renderMarkdown(t) + '</div>';
          el.dataset.wsMdRendered = '1';
        } catch(e){}
      });
    });
  }

  function renderAll() {
    try { renderBubbles(); } catch(e){ console.warn(e); }
    try { renderOtherOutputs(); } catch(e){}
  }

  // ---------- Schedule: run after each fetch, and as a safety net ----------
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() { pending = null; renderAll(); }, 500);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() {
      setTimeout(schedule, 300);
      setTimeout(schedule, 1500);
      setTimeout(schedule, 4000);
    });
    return p;
  };

  // Safety net: check every 3s (cheap — exits fast when nothing to do)
  setInterval(renderAll, 3000);

  function boot() { addStyles(); schedule(); console.log('[WS] Markdown renderer v4 active'); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[3] markdown_renderer.js: v4 — targets ONLY .message-bubble children of #chatStream + explicit output boxes")

# ============================================================
# 4. Cache-bust the injection
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print(f"[4] index.html: markdown_renderer.js v4 injected — panels={html.count('id=\"panel-\"')}")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[5] main.py OK")

print("\nDONE. Restart the server and hard-reload the browser.")
