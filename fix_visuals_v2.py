from pathlib import Path
import ast, re

# ============================================================
# FIX 1: Backend — image intent returns short text + image key ONLY
# ============================================================
mp = Path("main.py")
src = mp.read_text(encoding="utf-8")

# Replace the image intent return in _dispatch_intent
old_img_return = '''                data_uri = "data:image/png;base64," + _b64.b64encode(r.content).decode()
                return {"response": "Generated image for: " + prompt,
                        "result": data_uri, "image": data_uri,
                        "intent": "image_generation", "prompt": prompt, "seed": seed}'''

new_img_return = '''                data_uri = "data:image/png;base64," + _b64.b64encode(r.content).decode()
                return {"response": "Image generated for: " + prompt + " (seed " + str(seed) + ")",
                        "result": "image_generation_ok",
                        "image": data_uri,
                        "intent": "image_generation",
                        "prompt": prompt,
                        "seed": seed}'''

if old_img_return in src:
    src = src.replace(old_img_return, new_img_return, 1)
    print("[1] main.py: image intent no longer puts data URI in response/result")
else:
    print("[1] WARN: image return block not matched")

mp.write_text(src, encoding="utf-8")
ast.parse(src)
print("[1b] main.py OK")

# ============================================================
# FIX 2: Frontend — intercept /api/chat responses with .image
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove old injectors/dupes first
html = re.sub(r'<script id="ws-help-injector">[\s\S]*?</script>\s*', '', html)
html = re.sub(r'<script id="ws-image-style-fix">[\s\S]*?</script>\s*', '', html)
html = re.sub(r'<script id="ws-loader-cleanup">[\s\S]*?</script>\s*', '', html)
html = re.sub(r'<script id="ws-chat-img-fix">[\s\S]*?</script>\s*', '', html)
html = re.sub(r'<div id="chat-attach-bar"[\s\S]*?</script>\s*</div>\s*', '', html)

# Remove all injected ⓘ from panel titles
html = re.sub(r'(<div class="panel-title">[^<]*?)\s*\u24D8(\s*\u24D8)?', r'\1', html)
html = re.sub(r'(<div class="panel-title">[^<]*?)\s*&#9432;(\s*&#9432;)?', r'\1', html)
html = re.sub(r'(<div class="panel-title">[^<]*?)\s*ⓘ(\s*ⓘ)?', r'\1', html)

# Now inject a SINGLE combined script that handles:
#   - chat image rendering (from .image field)
#   - loader cleanup
#   - upload/add inline in chat footer
combined = '''<script id="ws-clean-fix">
(function(){
  'use strict';

  // ---------- 1. Intercept chat responses and render .image inline ----------
  var _f = window.fetch;
  window.fetch = function() {
    var url = String(arguments[0] || '');
    var p = _f.apply(this, arguments);
    if (url.indexOf('/api/chat') !== -1) {
      p.then(function(res){
        return res.clone().json();
      }).then(function(d){
        if (!d || !d.image || d.image.indexOf('data:image') !== 0) return;
        setTimeout(function(){
          var stream = document.getElementById('chatStream');
          if (!stream) return;
          var bubbles = stream.querySelectorAll('.message-bubble.message-agent');
          var last = bubbles[bubbles.length - 1];
          if (!last) return;
          var name = (last.querySelector('.agent-name') || {}).textContent || 'OrchestratorAgent:';
          last.innerHTML = '<div class="agent-name">' + name + '</div>';
          var img = document.createElement('img');
          img.src = d.image;
          img.style.cssText = 'max-width:100%;max-height:500px;border-radius:8px;margin-top:10px;display:block;';
          last.appendChild(img);
          if (d.seed) {
            var meta = document.createElement('div');
            meta.style.cssText = 'color:#94a3b8;font-size:12px;margin-top:6px;';
            meta.textContent = 'Prompt: ' + (d.prompt||'') + ' — seed ' + d.seed;
            last.appendChild(meta);
          }
        }, 200);
      }).catch(function(){});
    }
    return p;
  };

  // ---------- 2. Loader cleanup (safety net) ----------
  var origFetch2 = window.fetch;
  window.fetch = function(){
    var p = origFetch2.apply(this, arguments);
    var url = String(arguments[0] || '');
    if (url.indexOf('/api/') !== -1) {
      p.then(function(){
        setTimeout(function(){
          var l = document.getElementById('ws-loader');
          if (l) l.remove();
        }, 1500);
      });
    }
    return p;
  };

  // ---------- 3. Add Upload/Add/Clear inline in chat footer ----------
  function addChatAttach(){
    var footer = document.querySelector('#panel-chat .input-footer');
    if (!footer || document.getElementById('chat-attach-btn')) return;
    footer.style.position = 'relative';
    footer.style.display = 'flex';
    footer.style.alignItems = 'center';
    footer.style.gap = '8px';

    // Input file hidden
    var fi = document.createElement('input');
    fi.type = 'file';
    fi.id = 'chatFileInput';
    fi.style.display = 'none';
    fi.multiple = true;
    fi.onchange = function(e){
      for (var i = 0; i < e.target.files.length; i++) {
        (function(f){
          var reader = new FileReader();
          reader.onload = function(ev){
            var inp = document.getElementById('chatInput');
            inp.value = (inp.value || '') + '\\n--- ' + f.name + ' ---\\n' + ev.target.result.substring(0, 5000);
          };
          reader.readAsText(f);
        })(e.target.files[i]);
      }
    };
    footer.appendChild(fi);

    // Plus button
    var btn = document.createElement('button');
    btn.id = 'chat-attach-btn';
    btn.textContent = '+';
    btn.title = 'Attach file / Add URL';
    btn.style.cssText = 'background:#1e40af;color:white;border:0;border-radius:6px;padding:0 14px;height:38px;cursor:pointer;font-size:20px;font-weight:600;line-height:1;';
    btn.onclick = function(ev){
      ev.stopPropagation();
      var menu = document.getElementById('chat-attach-popup');
      if (menu) { menu.remove(); return; }
      menu = document.createElement('div');
      menu.id = 'chat-attach-popup';
      menu.style.cssText = 'position:absolute;bottom:60px;left:0;background:#0f172a;border:1px solid #334155;border-radius:10px;padding:6px;z-index:10000;box-shadow:0 20px 40px rgba(0,0,0,0.6);min-width:260px;';
      var items = [
        {i:'📎', t:'Upload File', a:function(){ fi.click(); }},
        {i:'🔗', t:'Add URL to Memory', a:function(){
          var u = prompt('Enter URL:');
          if (!u) return;
          fetch('/api/memory', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({query:u,text_content:u})})
            .then(function(r){return r.json();})
            .then(function(d){ alert('Submitted: ' + (d.response || d.result || 'ok')); })
            .catch(function(e){ alert('Failed: ' + e.message); });
        }},
        {i:'🖼️', t:'Generate Image', a:function(){
          var p = prompt('Image prompt:');
          if (!p) return;
          fetch('/api/image', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({prompt:p, style:'photorealistic'})})
            .then(function(r){return r.json();})
            .then(function(d){
              if (d.image) {
                var stream = document.getElementById('chatStream');
                var msg = document.createElement('div');
                msg.className = 'message-bubble message-agent';
                msg.innerHTML = '<div class="agent-name">OrchestratorAgent:</div>' +
                  '<img src="' + d.image + '" style="max-width:100%;border-radius:8px;margin-top:8px;display:block;">';
                stream.appendChild(msg);
              }
            });
        }},
        {i:'🌐', t:'Web Search', a:function(){
          var q = prompt('Search web for:');
          if (!q) return;
          var inp = document.getElementById('chatInput');
          inp.value = 'search web for ' + q;
          document.getElementById('btnSend').click();
        }},
        {i:'✖', t:'Clear Input', a:function(){ document.getElementById('chatInput').value = ''; }}
      ];
      items.forEach(function(it){
        var el = document.createElement('div');
        el.style.cssText = 'padding:9px 14px;border-radius:6px;cursor:pointer;color:#e2e8f0;font-size:13px;';
        el.textContent = it.i + ' ' + it.t;
        el.onmouseover = function(){ el.style.background = '#1e293b'; };
        el.onmouseout = function(){ el.style.background = ''; };
        el.onclick = function(){ menu.remove(); it.a(); };
        menu.appendChild(el);
      });
      footer.appendChild(menu);
    };
    // Insert before the input
    var input = footer.querySelector('input.command-input, #chatInput');
    if (input) {
      footer.insertBefore(btn, input);
    } else {
      footer.insertBefore(btn, footer.firstChild);
    }
  }

  setTimeout(addChatAttach, 500);
  setTimeout(addChatAttach, 1500);

  console.log('[WS] Clean fix active — chat img, dedupe i, inline attach');
})();
</script>'''

if 'ws-clean-fix' not in html:
    html = html.replace('</body>', combined + '\n</body>', 1)
    print("[2] index.html: clean fix injected")

# ============================================================
# FIX 3: Sidebar renumbering — 13. Tool Hub & Registry in position
# ============================================================
# Remove old standalone Tool Hub nav item if still present
html = re.sub(r'<li class="nav-item" data-target="panel-tools">[^<]*</li>\s*', '', html)
# Ensure panel-registry shows as "13"
html = re.sub(
    r'<li class="nav-item" data-target="panel-registry">[^<]*</li>',
    '<li class="nav-item" data-target="panel-registry">🛠️ 13. Tool Hub &amp; Registry</li>',
    html
)
# Remove old 21 numbered variant if any
html = re.sub(r'<li class="nav-item" data-target="panel-registry">🔧 21[^<]*</li>', '', html)

print("[3] Sidebar renumbered")

# ============================================================
# FIX 4: Panel title dedupe — remove HTML-embedded ⓘ
# ============================================================
# Also strip any duplicated " ⓘ ⓘ" or " ⓘ&#9432;" at end of panel titles
html = re.sub(r'(<div class="panel-title">[^<]*?)(\s*\u24D8)+(\s*</div>)', r'\1\3', html)

# ============================================================
# FIX 5: Remove wasted blank space in view panels
# ============================================================
extra_css = '''<style id="ws-layout-fix">
/* Remove wasted bottom space in panels */
.view-panel {
  min-height: auto !important;
  height: auto !important;
  padding-bottom: 0 !important;
}
.view-panel .content-area {
  min-height: auto !important;
  padding-bottom: 20px !important;
}
#panel-chat .content-area {
  max-height: calc(100vh - 200px) !important;
  overflow-y: auto;
}
.input-footer {
  padding: 12px 20px !important;
  background: #0b1220 !important;
  border-top: 1px solid #1e293b !important;
}
</style>'''

if 'ws-layout-fix' not in html:
    html = html.replace('</head>', extra_css + '\n</head>', 1)
    print("[4] index.html: wasted-space CSS injected")

# ============================================================
# FIX 6: Write it back
# ============================================================
p.write_text(html, encoding="utf-8")
print(f"[5] index.html saved — panels={html.count('id=\"panel-\"')}")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[6] main.py OK")

print("\nDONE.")
