from pathlib import Path
import ast, re, time, json

# ============================================================
# 1. Strengthen the prompt to enforce newlines around markdown
# ============================================================
mm = Path("core/prompts/mode_manager.py")
src = mm.read_bytes().decode("utf-8-sig")
src = src.lstrip("\ufeff")

STRONG_FMT = (
    "\\n\\nSTRICT FORMAT (must follow exactly):\\n"
    "1. Every heading must be on its own line: start with a NEWLINE, then ## or ###, then a SPACE, then the heading text, then TWO NEWLINES.\\n"
    "   Example:\\n"
    "     \\\\n\\\\n## Introduction\\\\n\\\\nBody text here...\\n"
    "2. Every bullet must be on its own line: NEWLINE, then - , then a space, then the item.\\n"
    "3. Bold must have spaces around it: 'this is **bold** word' not 'this is**bold**word'.\\n"
    "4. Blank line between every paragraph.\\n"
    "5. Code fences on their own line: ```python on one line, code, ``` on another.\\n"
    "6. No raw JSON output. Natural prose only."
)

def ensure_block(text, marker, block):
    """Append block to each mode if marker not present."""
    for key in ['auto','genius','skill_master','mental_block','clarity','phd',
                'mental_framework','brain_upgrade','code','research','debate']:
        pat = re.compile(r'"' + key + r'":\s*"((?:[^"\\\\]|\\\\.)*)"', re.DOTALL)
        def repl(m):
            body = m.group(1)
            if marker in body: return m.group(0)
            return '"' + key + '": "' + body + block.replace('"', '\\"') + '"'
        text = pat.sub(repl, text, count=1)
    return text

# Remove old weak format rules if present
src = re.sub(r'\\n\\nFORMAT RULES:.*?formatted prose\.', '', src, flags=re.DOTALL)
src = ensure_block(src, "STRICT FORMAT", STRONG_FMT)

mm.write_text(src, encoding="utf-8")
ast.parse(src)
print("[1] mode_manager.py: STRICT FORMAT rules injected")

# ============================================================
# 2. Rewrite markdown_renderer to handle inline markers
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  // Aggressive: turn inline "##Heading" or "## Heading" into proper headings
  // and "**bold**" into <strong>, even if the LLM forgot newlines.
  function renderMarkdown(md) {
    if (!md) return '';
    var text = String(md);

    // 1. Protect fenced code blocks first
    var codeBlocks = [];
    text = text.replace(/```([a-zA-Z0-9]*)\n?([\s\S]*?)```/g, function(_, lang, code) {
      var idx = codeBlocks.length;
      codeBlocks.push('<pre class="ws-code"><code>' + esc(code.replace(/^\n/, '')) + '</code></pre>');
      return '\u0000C' + idx + '\u0000';
    });

    // 2. Insert newlines before # markers even if missing
    //    "##Heading" → "\n\n## Heading\n\n"
    //    "#Title"    → "\n\n# Title\n\n"
    //    "###Sub"    → "\n\n### Sub\n\n"
    text = text.replace(/(#{1,6})([^\s#\n])/g, '\n\n$1 $2');
    text = text.replace(/(#{1,6})\s+/g, '\n\n$1 ');
    // Now ensure heading text ends with newline(s) — break at next # or end
    text = text.replace(/(#{1,6} [^\n#]{2,120}?)(\s)(?=[A-Z#])/g, '$1\n\n');

    // 3. Insert newlines before bullets even if missing
    text = text.replace(/([^\n])\s+[-•*]\s+/g, '$1\n- ');
    // Also at sentence ends: ". - item" → ".\n- item"
    text = text.replace(/\.\s*[-•]\s+/g, '.\n- ');

    // 4. Escape HTML now that structure is in place
    text = esc(text);

    // 5. Headings
    text = text.replace(/^### (.+?)(?:\n|$)/gm, '<h3>$1</h3>\n');
    text = text.replace(/^## (.+?)(?:\n|$)/gm,  '<h2>$1</h2>\n');
    text = text.replace(/^# (.+?)(?:\n|$)/gm,   '<h1>$1</h1>\n');

    // 6. HR
    text = text.replace(/^---+$/gm, '<hr>');

    // 7. Bold/italic (handle "**word**" with or without surrounding spaces)
    text = text.replace(/\*\*([^*\n]{1,200}?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_\n]{1,200}?)__/g,     '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]{1,200}?)\*(?!\*)/g, '$1<em>$2</em>');

    // 8. Inline code
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    // 9. Blockquote
    text = text.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');

    // 10. Bullet items
    text = text.replace(/^\s*[-•*]\s+(.+)$/gm, '<li>$1</li>');

    // 11. Numbered items
    text = text.replace(/^\s*\d+[.)]\s+(.+)$/gm, '<li class="num">$1</li>');

    // 12. Wrap lists
    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m) {
      return '<ol>' + m.replace(/<li class="num">/g, '<li>') + '</ol>';
    });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m) {
      return '<ul>' + m + '</ul>';
    });

    // 13. Restore code blocks
    text = text.replace(/\u0000C(\d+)\u0000/g, function(_, i){ return codeBlocks[+i]; });

    // 14. Paragraph wrapping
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
      '.ws-md h1 { font-size: 1.5em; margin: 0.9em 0 0.5em; color: #f1f5f9; font-weight: 700; border-bottom: 1px solid #334155; padding-bottom: 6px; }',
      '.ws-md h2 { font-size: 1.2em; margin: 1em 0 0.5em; color: #e2e8f0; font-weight: 600; }',
      '.ws-md h3 { font-size: 1.05em; margin: 0.8em 0 0.4em; color: #cbd5e1; font-weight: 600; }',
      '.ws-md p { margin: 0.7em 0; line-height: 1.7; color: #cbd5e1; }',
      '.ws-md ul, .ws-md ol { margin: 0.6em 0 0.6em 1.6em; padding: 0; }',
      '.ws-md li { margin: 0.35em 0; line-height: 1.65; color: #cbd5e1; }',
      '.ws-md strong { color: #f1f5f9; font-weight: 700; }',
      '.ws-md em { color: #cbd5e1; font-style: italic; }',
      '.ws-md blockquote { border-left: 3px solid #3b82f6; padding: 4px 12px; margin: 0.7em 0; color: #cbd5e1; font-style: italic; background: rgba(59,130,246,0.05); }',
      '.ws-md hr { border: 0; border-top: 1px solid #334155; margin: 1.2em 0; }',
      '.ws-md pre.ws-code { background: #0b1220; border: 1px solid #334155; border-radius: 8px; padding: 14px 16px; margin: 0.9em 0; overflow-x: auto; font-family: Consolas, "Courier New", monospace; font-size: 13px; line-height: 1.55; color: #e2e8f0; white-space: pre; }',
      '.ws-md code.ws-inline-code { background: #1e293b; color: #fbbf24; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 0.9em; }'
    ].join('\n');
    document.head.appendChild(s);
  }

  // Targeted, aggressive renderer: looks for panels AND chat bubbles
  function renderAll() {
    var selectors = [
      '.message-bubble', '.output-box', '.result-box', '.response-box',
      '[class*="response-box"]', '[class*="result-box"]', '[class*="output-box"]',
      '[data-output]', '[data-result]',
      '#panel-research .content-area > div:not(.card):not(.panel-header)',
      '#panel-business .content-area > div:not(.card)',
      '#panel-scrape .content-area > div:not(.card)',
      '#panel-chat .content-area'
    ];
    var rendered = 0;
    var seen = new Set();
    selectors.forEach(function(sel) {
      document.querySelectorAll(sel).forEach(function(el) {
        if (seen.has(el)) return;
        seen.add(el);
        if (el.dataset.wsMdRendered) return;
        var txt = el.textContent || '';
        var t = txt.trim();
        if (t.length < 30) return;
        // Skip if already structured
        if (el.querySelector('h1,h2,h3,ul,ol,pre.ws-code,blockquote')) return;
        // Skip pure JSON (unwrapper handles those)
        if (t.indexOf('{"') === 0) return;
        // Only render if it looks like markdown
        var hasMd = /(^|\n)\s*(#{1,6}\s|[-*•]\s|\d+[.)]\s)|\*\*[^*]+\*\*/.test(t)
                    || t.indexOf('##') > -1
                    || t.indexOf('**') > -1;
        if (!hasMd) return;
        try {
          el.innerHTML = '<div class="ws-md">' + renderMarkdown(t) + '</div>';
          el.dataset.wsMdRendered = '1';
          rendered++;
        } catch(e){ console.warn('[md]', e); }
      });
    });
    if (rendered > 0) console.log('[md] rendered ' + rendered + ' block(s)');
  }

  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function(){ pending = null; try { renderAll(); } catch(e){} }, 500);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function(){
      setTimeout(schedule, 200);
      setTimeout(schedule, 900);
      setTimeout(schedule, 2500);
      setTimeout(schedule, 5000);
    });
    return p;
  };

  function boot() { addStyles(); schedule(); console.log('[WS] Markdown renderer v2 active'); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[2] markdown_renderer.js: v2 (handles inline ## and ** without newlines)")

# ============================================================
# 3. Inject with cache-bust (idempotent)
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")

# Correct panel counter (the earlier script had an escaping bug)
panel_count = html.count('id="panel-')
print(f"[3] index.html: injected markdown_renderer.js — panels={panel_count}")

# ============================================================
# 4. Sanity checks
# ============================================================
ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[4] main.py OK")

if panel_count < 20:
    print("⚠️  WARNING: panel count seems low. Check index.html manually.")
else:
    print(f"[5] Panel count OK ({panel_count})")
