from pathlib import Path
import ast, re

# ============================================================
# 1. Inject markdown instruction into every system prompt
# ============================================================
mm = Path("core/prompts/mode_manager.py")
src = mm.read_text(encoding="utf-8")

FMT = (
    "\\n\\nOUTPUT FORMAT (always follow):\\n"
    "- Use Markdown. Start with a short paragraph.\\n"
    "- Use ## headings to separate sections.\\n"
    "- Use bullet lists (- item) for enumerations.\\n"
    "- Use **bold** for key terms.\\n"
    "- Use ``` fences for any code.\\n"
    "- Leave blank lines between paragraphs.\\n"
    "- Do NOT output raw JSON. Answer in natural, well-formatted prose."
)

# Append to each mode's prompt
def append_fmt(match):
    full = match.group(0)
    # full looks like: "auto": "text"
    # Insert FMT just before the closing quote
    return full[:-1] + FMT.replace("\\n", "\\n").replace('"', '\\"') + '"'

# Simpler: manually extend each known mode
for key in ['auto','genius','skill_master','mental_block','clarity','phd','mental_framework','brain_upgrade','code','research','debate']:
    pat = re.compile(r'"' + key + r'":\s*"((?:[^"\\\\]|\\\\.)*)"', re.DOTALL)
    def repl(m):
        body = m.group(1)
        if 'OUTPUT FORMAT' in body:
            return m.group(0)
        return '"' + key + '": "' + body + '\\n\\nOUTPUT FORMAT (always follow):\\n- Use Markdown. Start with a short paragraph.\\n- Use ## headings to separate sections.\\n- Use bullet lists (- item) for enumerations.\\n- Use **bold** for key terms.\\n- Use ``` fences for any code.\\n- Leave blank lines between paragraphs.\\n- Do NOT output raw JSON. Answer in natural, well-formatted prose."'
    src = pat.sub(repl, src, count=1)

mm.write_text(src, encoding="utf-8")
ast.parse(src)
print("[1] mode_manager.py: markdown format instructions added to all modes")

# ============================================================
# 2. Write the markdown renderer for the chat UI
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  // ---------- Minimal Markdown → HTML ----------
  function esc(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function renderMarkdown(md) {
    if (!md) return '';
    var text = String(md);

    // Split off fenced code blocks first
    var codeBlocks = [];
    text = text.replace(/```([a-zA-Z0-9]*)\n([\s\S]*?)```/g, function(_, lang, code) {
      var idx = codeBlocks.length;
      codeBlocks.push('<pre class="ws-code"><code data-lang="' + (lang || 'text') + '">' + esc(code) + '</code></pre>');
      return '\u0000CODE' + idx + '\u0000';
    });

    // Escape remaining HTML
    text = esc(text);

    // Headings
    text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+)$/gm,  '<h2>$1</h2>');
    text = text.replace(/^# (.+)$/gm,   '<h1>$1</h1>');

    // Horizontal rule
    text = text.replace(/^---+$/gm, '<hr>');

    // Bold + italic
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_]+)__/g,     '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');

    // Inline code
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    // Blockquote
    text = text.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');

    // Bullet lists (-, *, +)
    text = text.replace(/^\s*[-*+] (.+)$/gm, '<li>$1</li>');
    // Numbered lists
    text = text.replace(/^\s*\d+\.\s+(.+)$/gm, '<li class="num">$1</li>');
    // Wrap consecutive <li> in <ul>
    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m) {
      return '<ol>' + m.replace(/<li class="num">/g, '<li>') + '</ol>';
    });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m) {
      return '<ul>' + m + '</ul>';
    });

    // Restore code blocks
    text = text.replace(/\u0000CODE(\d+)\u0000/g, function(_, idx) { return codeBlocks[+idx]; });

    // Paragraphs: split by blank line, wrap non-tag blocks in <p>
    var blocks = text.split(/\n{2,}/);
    var out = blocks.map(function(b) {
      var t = b.trim();
      if (!t) return '';
      if (/^<(h[1-6]|ul|ol|pre|blockquote|hr|p)\b/.test(t)) return t;
      return '<p>' + t.replace(/\n/g, '<br>') + '</p>';
    }).join('\n');
    return out;
  }

  window.wsRenderMarkdown = renderMarkdown;

  // ---------- Auto-apply to all message bubbles ----------
  function enhanceMessageBubbles() {
    var bubbles = document.querySelectorAll(
      '.message-bubble, .chat-message, .agent-message, ' +
      '.output-box, .result-box, .response-box, ' +
      '[class*="response"], [class*="result"], [class*="output"]'
    );
    var count = 0;
    bubbles.forEach(function(b) {
      if (b.dataset.wsMdRendered) return;
      // Find the text holder (skip .agent-name subheaders)
      var holder = b.querySelector('.message-content, .bubble-text, .content') || b;
      // Don't touch if no text
      var txt = holder.textContent || '';
      if (txt.trim().length < 20) return;
      // Don't re-render if it looks like HTML already
      if (holder.querySelector('h1,h2,h3,ul,ol,pre,blockquote,p')) return;

      // Skip anything that looks like pure JSON (unwrapper handles that)
      if (txt.trim().indexOf('{"') === 0) return;

      try {
        holder.innerHTML = renderMarkdown(txt);
        b.dataset.wsMdRendered = '1';
        count++;
      } catch (e) { console.warn('[md]', e); }
    });
    if (count > 0) console.log('[md] rendered ' + count + ' bubble(s)');
  }

  // ---------- Add CSS for rendered markdown ----------
  function addStyles() {
    if (document.getElementById('ws-md-styles')) return;
    var s = document.createElement('style');
    s.id = 'ws-md-styles';
    s.textContent = `
      .message-bubble h1, .output-box h1 { font-size: 1.5em; margin: 0.6em 0 0.4em; color: #e2e8f0; font-weight: 600; }
      .message-bubble h2, .output-box h2 { font-size: 1.25em; margin: 0.8em 0 0.4em; color: #e2e8f0; font-weight: 600; }
      .message-bubble h3, .output-box h3 { font-size: 1.1em; margin: 0.6em 0 0.3em; color: #cbd5e1; font-weight: 600; }
      .message-bubble p, .output-box p { margin: 0.6em 0; line-height: 1.65; }
      .message-bubble ul, .message-bubble ol,
      .output-box ul, .output-box ol { margin: 0.5em 0 0.5em 1.4em; padding: 0; }
      .message-bubble li, .output-box li { margin: 0.25em 0; line-height: 1.6; }
      .message-bubble strong, .output-box strong { color: #f1f5f9; font-weight: 600; }
      .message-bubble em, .output-box em { color: #cbd5e1; font-style: italic; }
      .message-bubble blockquote, .output-box blockquote {
        border-left: 3px solid #3b82f6; padding-left: 12px;
        margin: 0.6em 0; color: #cbd5e1; font-style: italic;
      }
      .message-bubble hr, .output-box hr { border: 0; border-top: 1px solid #334155; margin: 1em 0; }
      .ws-code {
        background: #0b1220; border: 1px solid #334155; border-radius: 8px;
        padding: 12px 14px; margin: 0.8em 0; overflow-x: auto;
        font-family: 'Consolas', 'Courier New', monospace; font-size: 13px;
        line-height: 1.5; color: #e2e8f0;
      }
      .ws-code code { background: none; padding: 0; color: inherit; }
      .ws-inline-code {
        background: #1e293b; color: #fbbf24; padding: 2px 6px;
        border-radius: 4px; font-family: 'Consolas', monospace; font-size: 0.9em;
      }
    `;
    document.head.appendChild(s);
  }

  // ---------- Boot ----------
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() {
      pending = null;
      try { enhanceMessageBubbles(); } catch (e) { console.warn(e); }
    }, 400);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() {
      setTimeout(schedule, 150);
      setTimeout(schedule, 800);
      setTimeout(schedule, 2000);
    });
    return p;
  };

  function boot() {
    addStyles();
    schedule();
    console.log('[WS] Markdown renderer active');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[2] markdown_renderer.js: written")

# ============================================================
# 3. Inject markdown_renderer.js into index.html
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove old tag if present
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)

# Add with cache-bust
import time
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
    print("[3] index.html: markdown_renderer.js injected")

p.write_text(html, encoding="utf-8")
print("[OK] Panels: " + str(html.count('<div id="panel-')))

# ============================================================
# 4. Also: harden json_unwrapper to NOT touch markdown-rendered boxes
# ============================================================
jp = Path("ui/json_unwrapper.js")
j = jp.read_text(encoding="utf-8")
if "dataset.wsMdRendered" not in j:
    j = j.replace(
        "if (el.dataset.wsUnwrapped) return;",
        "if (el.dataset.wsUnwrapped) return;\n      if (el.dataset.wsMdRendered) return;"
    )
    jp.write_text(j, encoding="utf-8")
    print("[4] json_unwrapper.js: skips markdown-rendered boxes")
