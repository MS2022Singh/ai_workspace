from pathlib import Path
import re, ast

# ============================================================
# 1. main.py — accept `url` field in UniversalPayload
# ============================================================
p = Path("main.py")
src = p.read_text(encoding="utf-8")
changed = False

if "    url: Optional[str] = None" not in src:
    src = src.replace(
        'style: Optional[str] = None',
        'style: Optional[str] = None\n    url: Optional[str] = None',
        1
    )
    changed = True
    print("[1a] UniversalPayload: added url field")

old_get = 'return self.prompt or self.query or self.topic or self.message or self.command or "System Default Request"'
new_get = 'return self.prompt or self.query or self.topic or self.message or self.command or self.url or "System Default Request"'
if "or self.url" not in src:
    src = src.replace(old_get, new_get, 1)
    changed = True
    print("[1b] get_text(): now reads url field")

if changed:
    ast.parse(src)
    p.write_text(src, encoding="utf-8")
    print("[1c] main.py syntax OK")

# ============================================================
# 2. json_unwrapper.js — walk ALL text nodes, not just classed divs
# ============================================================
Path("ui/json_unwrapper.js").write_text('''(function() {
  'use strict';

  // Extract the value of "response" or "result" from a raw JSON string
  function extractResponse(raw) {
    if (!raw || raw.indexOf('{"response"') === -1) return null;
    // Find the "response" or "result" key value
    var keys = ['response', 'result', 'report', 'code', 'output', 'storyboard', 'debate'];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      // Match "key":"..." allowing escaped quotes
      var re = new RegExp('"' + k + '"\\\\s*:\\\\s*"((?:[^"\\\\\\\\]|\\\\\\\\.)*)"');
      var m = raw.match(re);
      if (m && m[1] && m[1].length > 5) {
        try {
          // Unescape JSON string
          return JSON.parse('"' + m[1] + '"');
        } catch (e) {
          // Fallback: manual unescape
          return m[1]
            .replace(/\\\\\\\\n/g, '\\n')
            .replace(/\\\\\\\\"/g, '"')
            .replace(/\\\\\\\\\\\\\\\\/g, '\\\\');
        }
      }
    }
    return null;
  }

  function unwrapAll() {
    // Walk every text node in the DOM
    var walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
      null,
      false
    );
    var targets = [];
    var n;
    while ((n = walker.nextNode())) {
      var t = n.nodeValue || '';
      if (t.indexOf('{"response"') !== -1 || t.indexOf('{\\"response\\"') !== -1) {
        targets.push(n);
      }
    }
    targets.forEach(function(textNode) {
      var parent = textNode.parentElement;
      if (!parent) return;
      if (parent.dataset.wsUnwrapped) return;
      var full = parent.textContent || '';
      var clean = extractResponse(full);
      if (!clean) return;
      // Preserve any prefix like "✓ Audit Result: "
      var prefixIdx = full.indexOf('{"response"');
      var prefix = prefixIdx > 0 ? full.substring(0, prefixIdx) : '';
      parent.textContent = prefix + clean;
      parent.dataset.wsUnwrapped = '1';
    });
  }

  // Run on load, and after each API call (debounced)
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() {
      pending = null;
      try { unwrapAll(); } catch (e) { console.warn('[unwrap]', e); }
    }, 500);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() { setTimeout(schedule, 200); setTimeout(schedule, 1000); });
    return p;
  };

  function boot() {
    setTimeout(schedule, 400);
    setTimeout(schedule, 1500);
    setTimeout(schedule, 3000);
    console.log('[WS] JSON unwrapper v3 active');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("[2] json_unwrapper.js: v3 (TreeWalker-based)")

# ============================================================
# 3. index.html — replace inline script (remove throttle, add normalizer)
# ============================================================
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove old inline script
html = re.sub(r'<script id="ws-tool-inline">.*?</script>\s*', '', html, flags=re.DOTALL)

# Inject new one
inline = '''<script id="ws-tool-inline">
(function() {
  'use strict';

  // ---------------------------------------------------------
  // 1. Global JSON response normalizer
  //    Ensures EVERY response from the API has .response, .result,
  //    .code, .output, .text all pointing to the same string.
  // ---------------------------------------------------------
  var origJson = Response.prototype.json;
  Response.prototype.json = function() {
    return origJson.call(this).then(function(data) {
      if (!data || typeof data !== 'object' || Array.isArray(data)) return data;
      if (data.image) return data; // skip image responses
      var text = data.response || data.result || data.report || data.code ||
                 data.output || data.text || data.content || data.answer ||
                 data.storyboard || data.debate || data.message || '';
      if (typeof text !== 'string') text = JSON.stringify(text);
      if (text) {
        data.response = text;
        data.result = text;
        data.text = text;
        data.content = text;
        if (!data.code) data.code = text;
        if (!data.output) data.output = text;
        if (!data.report) data.report = text;
        if (!data.storyboard) data.storyboard = text;
        if (!data.debate) data.debate = text;
      }
      return data;
    });
  };

  // ---------------------------------------------------------
  // 2. Tool catalog + registry loaders (no throttle, no observers)
  // ---------------------------------------------------------
  window.loadToolsCatalog = function() {
    var box = document.getElementById('toolsCatalogContainer');
    if (!box) return;
    box.innerHTML = '<em style="color:#94a3b8;">Loading…</em>';
    fetch('/api/tools/catalog')
      .then(function(r){ return r.json(); })
      .then(function(d){
        var tools = (d.tools || []).slice();
        if (!tools.length) {
          box.innerHTML = '<em style="color:#94a3b8;">No tools registered yet. Use 🔧 Tool Registry panel.</em>';
          return;
        }
        tools.sort(function(a, b){
          var ac = a.status === 'cloned' ? 0 : 1;
          var bc = b.status === 'cloned' ? 0 : 1;
          return ac - bc || String(a.name).localeCompare(String(b.name));
        });
        box.innerHTML = '<div style="max-height:55vh;overflow-y:auto;">' + tools.map(function(t){
          var n = String(t.name || '').replace(/[<>"]/g, '');
          var s = String(t.status || 'registered');
          var c = s === 'cloned' ? '#10b981' : '#f59e0b';
          return '<div style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
                 '<span>🧩 <b>' + n + '</b></span>' +
                 '<span style="color:' + c + ';font-size:12px;">' + s + '</span></div>';
        }).join('') + '</div>';
      })
      .catch(function(e){
        box.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
      });
  };

  window.registryLoadTools = function() {
    var list = document.getElementById('registry-list');
    if (!list) return;
    list.innerHTML = '<em>Loading…</em>';
    fetch('/api/tools/list')
      .then(function(r){ return r.json(); })
      .then(function(d){
        var tools = d.tools || [];
        if (!tools.length) {
          list.innerHTML = '<em>No tools registered. Add one above.</em>';
          return;
        }
        list.innerHTML = tools.map(function(t){
          var n = String(t.name || '').replace(/[<>"]/g, '');
          var s = String(t.status || 'registered');
          var c = s === 'cloned' ? '#10b981' : '#f59e0b';
          return '<div class="toggle-row" data-name="' + n + '" style="display:flex;justify-content:space-between;align-items:center;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
                 '<div><b>' + n + '</b> <span style="color:' + c + ';font-size:11px;">' + s + '</span></div>' +
                 '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:4px 12px;font-size:12px;" onclick="registryRemoveTool(\\'' + n + '\\')">Remove</button>' +
                 '</div>';
        }).join('');
      })
      .catch(function(e){
        list.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
      });
  };

  window.registryAddTool = function() {
    var inp = document.getElementById('registry-url-input');
    var st  = document.getElementById('registry-status');
    var url = (inp.value || '').trim();
    if (!url) { st.textContent = '⚠ Enter a URL first.'; st.style.color = '#f59e0b'; return; }
    st.textContent = '⏳ Cloning and registering…'; st.style.color = '#94a3b8';
    fetch('/api/tools/add', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({url: url})
    })
      .then(function(r){ return r.json(); })
      .then(function(d){
        st.textContent = '✅ ' + (d.status || 'ok') + (d.detail ? ' — ' + d.detail : '');
        st.style.color = '#10b981';
        inp.value = '';
        window.registryLoadTools();
      })
      .catch(function(e){ st.textContent = '❌ ' + e.message; st.style.color = '#ef4444'; });
  };

  window.registryRemoveTool = function(name) {
    if (!confirm('Remove "' + name + '"?')) return;
    fetch('/api/tools/remove', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name: name, delete_files: false})
    }).then(function(){ window.registryLoadTools(); });
  };

  window.registryFilter = function() {
    var q = (document.getElementById('registry-filter').value || '').toLowerCase();
    document.querySelectorAll('#registry-list .toggle-row').forEach(function(row){
      row.style.display = row.textContent.toLowerCase().indexOf(q) !== -1 ? '' : 'none';
    });
  };

  // ---------------------------------------------------------
  // 3. Trigger loads on nav click (NO MutationObserver, NO throttle)
  // ---------------------------------------------------------
  document.addEventListener('click', function(e){
    var nav = e.target.closest('.nav-item');
    if (!nav) return;
    var t = (nav.dataset || {}).target;
    if (t === 'panel-tools')    setTimeout(window.loadToolsCatalog, 200);
    if (t === 'panel-registry') setTimeout(window.registryLoadTools, 200);
  }, true);

  console.log('[WS] Inline v4 loaded — normalizer + click-only tools');
})();
</script>'''

if '</body>' in html:
    html = html.replace('</body>', inline + '\n</body>', 1)
    print("[3] index.html: inline script v4 injected")

p.write_text(html, encoding="utf-8")

# Verify
count = html.count('<div id="panel-')
print("[OK] Panels: " + str(count))

# Sanity: ensure main.py still parses
ast.parse(Path("main.py").read_text(encoding="utf-8"))
print("[OK] main.py OK")
