from pathlib import Path
import ast, re, time

# ============================================================
# 1. engine.py — add anti-loop parameters
# ============================================================
e = Path("core/llm/engine.py")
esrc = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

# Add repeat/frequency penalties and stop tokens to _call kwargs
new_kwargs = '''    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ],
        "timeout": 300,
        "temperature": 0.7,
        "max_tokens": 2048,
        "frequency_penalty": 0.4,
        "presence_penalty": 0.2,
        "stop": ["\\nL. P. C.", "\\nL.P.C.", "<|endoftext|>", "\\n\\nL. P."]
    }'''

old_kwargs_pattern = re.compile(
    r'    kwargs = \{[^}]*?"max_tokens":\s*\d+[^}]*?\}',
    re.DOTALL
)

if old_kwargs_pattern.search(esrc):
    esrc = old_kwargs_pattern.sub(new_kwargs, esrc, count=1)
    print("[1a] engine.py: added frequency_penalty + stop tokens")
else:
    print("[1a] WARNING: kwargs pattern not matched — inspect engine.py")

# Also pass repeat_penalty via Ollama options (num_predict cap)
if "num_predict" not in esrc:
    esrc = esrc.replace(
        '"max_tokens": 2048,',
        '"max_tokens": 2048,\n        "num_predict": 2048,\n        "repeat_penalty": 1.15,'
    )
    print("[1b] engine.py: added num_predict + repeat_penalty")

# Also reduce max_tokens to prevent very long outputs
esrc = re.sub(r'"max_tokens":\s*\d+,', '"max_tokens": 2048,', esrc)

e.write_text(esrc, encoding="utf-8")
ast.parse(esrc)
print("[1c] engine.py syntax OK")

# ============================================================
# 2. mode_manager.py — add anti-repetition rule
# ============================================================
mm = Path("core/prompts/mode_manager.py")
msrc = mm.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

ANTI_LOOP = (
    "\\n\\nCRITICAL: Do NOT repeat words, sentences, initials, or letters. "
    "Do NOT write things like 'L. P. C. M. L. P. C. M.'. "
    "When you have answered the question, STOP. "
    "Never output the same phrase more than once."
)

def inject_anti(text):
    for key in ['auto','genius','skill_master','mental_block','clarity','phd',
                'mental_framework','brain_upgrade','code','research','debate']:
        pat = re.compile(r'"' + key + r'":\s*"((?:[^"\\\\]|\\\\.)*)"', re.DOTALL)
        def repl(m):
            body = m.group(1)
            if "CRITICAL: Do NOT repeat" in body: return m.group(0)
            return '"' + key + '": "' + body + ANTI_LOOP.replace('"', '\\"') + '"'
        text = pat.sub(repl, text, count=1)
    return text

msrc = inject_anti(msrc)
mm.write_text(msrc, encoding="utf-8")
ast.parse(msrc)
print("[2] mode_manager.py: anti-loop rule injected")

# ============================================================
# 3. markdown_renderer.js — MUCH more aggressive
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  // ------------------ Render ------------------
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

    // Fix "##Heading" → "## Heading"
    text = text.replace(/(#{1,6})([^\s#\n])/g, '$1 $2');
    // Fix "## HeadingBody" → "## Heading\n\nBody"
    // Heuristic: after a heading-like run of 2-8 words, break at the first capital word
    text = text.replace(/(#{1,6} [A-Z][^\n#]{2,60}?)([A-Z][a-z])/g, '$1\n\n$2');
    // Also break after known heading patterns that end with a colon or short word
    text = text.replace(/(#{1,6} [^\n]{2,60}?)(?=Introduction|Conclusion|Abstract|References|Applications|Theory|Overview|Fundamentals|Historical|Techniques|Related)/g, '$1\n\n');

    // Ensure newlines before headings
    text = text.replace(/([^\n])\s*(#{1,6} )/g, '$1\n\n$2');

    // Bullets inline
    text = text.replace(/([^\n])\s*[-•*]\s+([A-Z])/g, '$1\n- $2');

    // Escape
    text = esc(text);

    // Headings
    text = text.replace(/^### (.+?)(?:\n|$)/gm, '<h3>$1</h3>\n');
    text = text.replace(/^## (.+?)(?:\n|$)/gm,  '<h2>$1</h2>\n');
    text = text.replace(/^# (.+?)(?:\n|$)/gm,   '<h1>$1</h1>\n');

    // HR
    text = text.replace(/^---+$/gm, '<hr>');

    // Bold/italic
    text = text.replace(/\*\*([^*\n]{1,200}?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_\n]{1,200}?)__/g, '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]{1,200}?)\*(?!\*)/g, '$1<em>$2</em>');

    // Inline code
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    // Bullets
    text = text.replace(/^\s*[-•*]\s+(.+)$/gm, '<li>$1</li>');
    text = text.replace(/^\s*\d+[.)]\s+(.+)$/gm, '<li class="num">$1</li>');

    // Wrap lists
    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m){ return '<ol>' + m.replace(/<li class="num">/g,'<li>') + '</ol>'; });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m){ return '<ul>' + m + '</ul>'; });

    // Restore code blocks
    text = text.replace(/\u0000C(\d+)\u0000/g, function(_, i){ return codeBlocks[+i]; });

    // Paragraphs
    var blocks = text.split(/\n{2,}/);
    return blocks.map(function(b){
      var t = b.trim();
      if (!t) return '';
      if (/^<(h[1-6]|ul|ol|pre|blockquote|hr|p)\b/.test(t)) return t;
      return '<p>' + t.replace(/\n/g, '<br>') + '</p>';
    }).join('\n');
  }

  window.wsRenderMarkdown = renderMarkdown;

  // ------------------ Styles ------------------
  function addStyles() {
    if (document.getElementById('ws-md-styles')) return;
    var s = document.createElement('style');
    s.id = 'ws-md-styles';
    s.textContent = [
      '.ws-md h1 { font-size: 1.55em; margin: 1em 0 0.5em; color: #f1f5f9; font-weight: 700; border-bottom: 1px solid #334155; padding-bottom: 8px; }',
      '.ws-md h2 { font-size: 1.25em; margin: 1.1em 0 0.5em; color: #e2e8f0; font-weight: 600; }',
      '.ws-md h3 { font-size: 1.08em; margin: 0.9em 0 0.4em; color: #cbd5e1; font-weight: 600; }',
      '.ws-md p { margin: 0.75em 0; line-height: 1.75; color: #cbd5e1; }',
      '.ws-md ul, .ws-md ol { margin: 0.7em 0 0.7em 1.6em; padding: 0; }',
      '.ws-md li { margin: 0.4em 0; line-height: 1.7; color: #cbd5e1; }',
      '.ws-md strong { color: #f1f5f9; font-weight: 700; }',
      '.ws-md blockquote { border-left: 3px solid #3b82f6; padding: 6px 14px; margin: 0.8em 0; color: #cbd5e1; font-style: italic; background: rgba(59,130,246,0.06); border-radius: 0 4px 4px 0; }',
      '.ws-md hr { border: 0; border-top: 1px solid #334155; margin: 1.3em 0; }',
      '.ws-md pre.ws-code { background: #0b1220; border: 1px solid #334155; border-radius: 8px; padding: 14px 16px; margin: 1em 0; overflow-x: auto; font-family: Consolas, monospace; font-size: 13px; line-height: 1.55; color: #e2e8f0; white-space: pre; }',
      '.ws-md code.ws-inline-code { background: #1e293b; color: #fbbf24; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 0.9em; }',
      '.ws-md > *:first-child { margin-top: 0; }'
    ].join('\n');
    document.head.appendChild(s);
  }

  // ------------------ Detect what to render ------------------
  function looksLikeMarkdown(t) {
    if (!t || t.length < 30) return false;
    // Has any of these signals?
    return (
      /(^|\n)\s*#{1,6}\s/.test(t) ||       // heading at line start
      t.indexOf('##') > -1 ||                // any ## anywhere
      /\*\*[^*\n]+\*\*/.test(t) ||          // bold
      /(^|\n)\s*[-•]\s/.test(t) ||          // bullet
      /```/.test(t) ||                       // code fence
      /(^|\n)\s*\d+[.)]\s/.test(t)          // numbered
    );
  }

  function findRenderTargets() {
    // Broad set of selectors that might hold output
    var sels = [
      '.message-bubble',
      '.chat-message',
      '[class*="message"]',
      '.output-box', '.result-box', '.response-box', '.report-box',
      '[class*="output-box"]', '[class*="result-box"]', '[class*="response-box"]',
      '[data-output]', '[data-result]',
      // panel-specific output areas (dark background divs)
      '#panel-research .content-area > div',
      '#panel-business .content-area > div',
      '#panel-scrape .content-area > div',
      '#panel-coding .content-area > div',
      '#panel-video .content-area > div',
      '#panel-audio .content-area > div',
      '#panel-workflow .content-area > div',
      '#panel-security .content-area > div',
      '#panel-memory .content-area > div'
    ];
    var targets = new Set();
    sels.forEach(function(sel) {
      try {
        document.querySelectorAll(sel).forEach(function(el) {
          // Skip cards that only hold inputs
          if (el.classList.contains('card')) return;
          if (el.querySelector('input, select, textarea, button') && el.children.length < 5) {
            // Probably an input card — but only skip if it doesn't ALSO have long text
            if ((el.textContent || '').trim().length < 100) return;
          }
          targets.add(el);
        });
      } catch(e){}
    });
    return Array.from(targets);
  }

  function renderAll() {
    var targets = findRenderTargets();
    var rendered = 0;
    targets.forEach(function(el) {
      if (el.dataset.wsMdRendered) return;
      var t = (el.textContent || '').trim();
      if (!looksLikeMarkdown(t)) return;
      // Already rendered?
      if (el.querySelector('h1.ws-h, h2, h3, ul.ws-list, ol, pre.ws-code')) return;
      // Pure JSON? skip (unwrapper)
      if (t.indexOf('{"') === 0) return;
      try {
        el.innerHTML = '<div class="ws-md">' + renderMarkdown(t) + '</div>';
        el.dataset.wsMdRendered = '1';
        rendered++;
      } catch(e) { console.warn('[md render]', e); }
    });
    if (rendered > 0) console.log('[md] rendered ' + rendered + ' block(s)');
  }

  // ------------------ Schedule ------------------
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() { pending = null; try { renderAll(); } catch(e){} }, 600);
  }

  // Hook fetch
  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() {
      setTimeout(schedule, 200);
      setTimeout(schedule, 1200);
      setTimeout(schedule, 3000);
      setTimeout(schedule, 6000);
    });
    return p;
  };

  // Fallback periodic sweep (every 4s) — safe, exits fast if nothing to do
  setInterval(schedule, 4000);

  function boot() {
    addStyles();
    schedule();
    console.log('[WS] Markdown renderer v3 active — aggressive selectors + repeat-guard');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[3] markdown_renderer.js: v3 (aggressive + periodic + broader selectors)")

# ============================================================
# 4. Inject cache-busted
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print("[4] index.html: markdown_renderer.js v3 injected")

# Sanity
ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[5] main.py OK")

print("\nDONE — loop guard + aggressive markdown renderer")
