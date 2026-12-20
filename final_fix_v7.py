from pathlib import Path
import ast, re, time

# ============================================================
# 1. engine.py — patch with regex (survives whitespace changes)
# ============================================================
e = Path("core/llm/engine.py")
src = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

if "frequency_penalty" not in src:
    # Match the acompletion(...) call as a whole and inject params
    m = re.search(
        r'(resp\s*=\s*await\s+litellm\.acompletion\()([\s\S]*?)(\n\s*\))',
        src
    )
    if m:
        header, body, closer = m.group(1), m.group(2), m.group(3)
        # Ensure the body's last comma line has our new params appended
        body_stripped = body.rstrip()
        if not body_stripped.rstrip().endswith(","):
            body_stripped += ","
        new_body = (
            body_stripped +
            "\n            frequency_penalty=0.5,"
            "\n            presence_penalty=0.3,"
            "\n            extra_body={\"repeat_penalty\": 1.2},"
            "\n        "
        )
        src = src[:m.start()] + header + new_body + closer + src[m.end():]
        e.write_text(src, encoding="utf-8")
        print("[1] engine.py: anti-loop params injected via regex")
    else:
        print("[1] WARNING: could not find acompletion call via regex")
else:
    print("[1] SKIP: engine.py already has frequency_penalty")

ast.parse(src)
print("[1b] engine.py syntax OK")

# ============================================================
# 2. markdown_renderer.js — patch textContent/innerHTML setters
# ============================================================
Path("ui/markdown_renderer.js").write_text(r'''(function() {
  'use strict';

  // ---------- Markdown parser ----------
  function esc(s) {
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function renderMarkdown(md) {
    if (!md) return '';
    var text = String(md);
    var codeBlocks = [];

    text = text.replace(/```([a-zA-Z0-9]*)\n?([\s\S]*?)```/g, function(_, lang, code) {
      var i = codeBlocks.length;
      codeBlocks.push('<pre class="ws-code"><code>' + esc(code.replace(/^\n/,'')) + '</code></pre>');
      return '\u0000C' + i + '\u0000';
    });

    // Ensure space after # and newline before heading
    text = text.replace(/(#{1,6})([^\s#\n])/g, '$1 $2');
    text = text.replace(/([^\n])(#{1,6}\s)/g, '$1\n\n$2');
    // Split inline heading+body: "## Heading BodyText"
    text = text.replace(/(#{1,6} [A-Z][A-Za-z0-9 \-&:,]{2,40}?)\s+([A-Z][a-z])/g, '$1\n\n$2');
    // Split numbered items: "text1. Item" → "text\n\n1. Item"
    text = text.replace(/([a-z.)])(\d+\.\s+[A-Z])/g, '$1\n\n$2');

    text = esc(text);

    text = text.replace(/^### (.+?)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+?)$/gm,  '<h2>$1</h2>');
    text = text.replace(/^# (.+?)$/gm,   '<h1>$1</h1>');
    text = text.replace(/^---+$/gm, '<hr>');

    text = text.replace(/\*\*([^*\n]{1,200}?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_\n]{1,200}?)__/g, '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]{1,200}?)\*(?!\*)/g, '$1<em>$2</em>');
    text = text.replace(/`([^`\n]+)`/g, '<code class="ws-inline-code">$1</code>');

    text = text.replace(/^\s*[-•]\s+(.+)$/gm, '<li>$1</li>');
    text = text.replace(/^\s*\d+[.)]\s+(.+)$/gm, '<li class="num">$1</li>');

    text = text.replace(/(?:<li class="num">.*?<\/li>\s*)+/gs, function(m){
      return '<ol>' + m.replace(/<li class="num">/g,'<li>') + '</ol>';
    });
    text = text.replace(/(?:<li>.*?<\/li>\s*)+/gs, function(m){
      return '<ul>' + m + '</ul>';
    });

    text = text.replace(/\u0000C(\d+)\u0000/g, function(_, i){ return codeBlocks[+i]; });

    return text.split(/\n{2,}/).map(function(b){
      var t = b.trim();
      if (!t) return '';
      if (/^<(h[1-6]|ul|ol|pre|blockquote|hr|p)\b/.test(t)) return t;
      return '<p>' + t.replace(/\n/g,'<br>') + '</p>';
    }).join('\n');
  }

  window.wsRenderMarkdown = renderMarkdown;

  // ---------- Styles ----------
  function addStyles() {
    if (document.getElementById('ws-md-styles')) return;
    var s = document.createElement('style');
    s.id = 'ws-md-styles';
    s.textContent = [
      '.ws-md h1 { font-size:1.5em; margin:1em 0 0.5em; color:#f1f5f9; font-weight:700; border-bottom:1px solid #334155; padding-bottom:8px; }',
      '.ws-md h2 { font-size:1.2em; margin:1em 0 0.5em; color:#e2e8f0; font-weight:600; }',
      '.ws-md h3 { font-size:1.05em; margin:0.8em 0 0.4em; color:#cbd5e1; font-weight:600; }',
      '.ws-md p { margin:0.7em 0; line-height:1.7; color:#cbd5e1; }',
      '.ws-md ul, .ws-md ol { margin:0.6em 0 0.6em 1.5em; padding:0; }',
      '.ws-md li { margin:0.3em 0; line-height:1.65; color:#cbd5e1; }',
      '.ws-md strong { color:#f1f5f9; font-weight:700; }',
      '.ws-md pre.ws-code { background:#0b1220; border:1px solid #334155; border-radius:8px; padding:12px 14px; margin:0.8em 0; overflow-x:auto; font-family:Consolas,monospace; font-size:13px; line-height:1.55; color:#e2e8f0; white-space:pre; }',
      '.ws-md code.ws-inline-code { background:#1e293b; color:#fbbf24; padding:2px 6px; border-radius:4px; font-family:Consolas,monospace; font-size:0.9em; }',
    ].join('\n');
    document.head.appendChild(s);
  }

  // ---------- KEY INNOVATION: intercept textContent setter ----------
  // Any element that gets text written to it AND is a message bubble
  // or panel output will be converted to markdown HTML instead.
  var MESSAGE_SELECTORS = [
    '.message-bubble',
    '.output-box', '.result-box', '.response-box', '.report-box',
    '[class*="response-box"]', '[class*="result-box"]', '[class*="output-box"]'
  ];

  function isMessageElement(el) {
    if (!el || !el.nodeType || el.nodeType !== 1) return false;
    // Skip our own rendered content
    if (el.classList && el.classList.contains('ws-md')) return false;
    if (el.dataset && el.dataset.wsMdSkip === '1') return false;
    // Check if element matches selectors OR lives inside #chatStream
    for (var i = 0; i < MESSAGE_SELECTORS.length; i++) {
      try { if (el.matches(MESSAGE_SELECTORS[i])) return true; } catch(e){}
    }
    if (el.closest && (el.closest('#chatStream') || el.closest('#panel-research .content-area'))) {
      // Only direct-ish children, not the container
      if (el.classList && el.classList.contains('chat-stream')) return false;
      if (el.classList && el.classList.contains('content-area')) return false;
      return true;
    }
    return false;
  }

  // Hook textContent setter
  var proto = Object.getPrototypeOf(document.createElement('div'));
  var textContentDesc = Object.getOwnPropertyDescriptor(proto, 'textContent');
  var originalTextSetter = textContentDesc.set;
  Object.defineProperty(proto, 'textContent', {
    set: function(value) {
      if (typeof value === 'string' && value.length > 30 && isMessageElement(this)) {
        // Looks like markdown?
        if (value.indexOf('##') > -1 || value.indexOf('**') > -1 ||
            value.indexOf('```') > -1 || value.match(/^\s*[-•]\s/m) ||
            value.match(/^\s*\d+[.)]\s/m)) {
          try {
            this.innerHTML = '<div class="ws-md">' + renderMarkdown(value) + '</div>';
            if (this.dataset) this.dataset.wsMdRendered = '1';
            return;
          } catch(e) {}
        }
      }
      return originalTextSetter.call(this, value);
    },
    get: textContentDesc.get,
    configurable: true
  });
  console.log('[WS] textContent interceptor installed');

  // ---------- Fallback: post-render sweeps ----------
  function sweep() {
    var stream = document.getElementById('chatStream');
    if (stream) {
      stream.querySelectorAll(':scope > .message-bubble').forEach(function(b){
        if (b.dataset.wsMdRendered) return;
        var t = (b.textContent || '').trim();
        if (t.length < 30) return;
        if (b.querySelector('h1,h2,h3,ul,ol,pre.ws-code')) return;
        if (t.startsWith('{"')) return;
        var agent = b.querySelector('.agent-name');
        var an = agent ? agent.textContent : '';
        var body = t.replace(an, '').trim();
        if (!body) return;
        b.innerHTML = (an?'<div class="agent-name">'+an+'</div>':'') + '<div class="ws-md">' + renderMarkdown(body) + '</div>';
        b.dataset.wsMdRendered = '1';
      });
    }
    // Research / Business / etc
    ['#panel-research .content-area','#panel-business .content-area',
     '#panel-scrape .content-area','#panel-coding .content-area'].forEach(function(sel){
      var container = document.querySelector(sel);
      if (!container) return;
      Array.from(container.children).forEach(function(el){
        if (el.classList && (el.classList.contains('card') || el.classList.contains('alert-bar') || el.classList.contains('panel-header'))) return;
        if (el.dataset.wsMdRendered) return;
        var t = (el.textContent || '').trim();
        if (t.length < 30) return;
        if (el.querySelector('h1,h2,h3,ul,ol,pre.ws-code')) return;
        if (t.startsWith('{"')) return;
        if (t.indexOf('##') === -1 && t.indexOf('**') === -1) return;
        el.innerHTML = '<div class="ws-md">' + renderMarkdown(t) + '</div>';
        el.dataset.wsMdRendered = '1';
      });
    });
  }

  function schedule() { setTimeout(sweep, 400); setTimeout(sweep, 1500); setTimeout(sweep, 3500); }

  var origFetch = window.fetch;
  window.fetch = function(){
    var p = origFetch.apply(this, arguments);
    p.then(schedule);
    return p;
  };

  setInterval(sweep, 4000);

  function boot(){ addStyles(); schedule(); console.log('[WS] Markdown renderer v5 active (interceptor)'); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[2] markdown_renderer.js: v5 with textContent interceptor")

# ============================================================
# 3. Cache-bust injection
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print("[3] index.html: markdown_renderer.js v5 injected")

# Correct panel count (my earlier scripts had a quote-escape bug)
n_panels = html.count('id="panel-')
print(f"[4] Panel count: {n_panels}")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[5] main.py OK")
