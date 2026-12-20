from pathlib import Path
import re

# ---------- 1. Wipe ALL external tool scripts ----------
for f in ["tool_catalog_loader.js", "tool_registry.js", "tool_scripts.js", "ui_enhancer.js", "tool_add_bar.js"]:
    p = Path("ui") / f
    if p.exists():
        p.write_text("/* disabled - logic moved to inline script */\n", encoding="utf-8")
        print(f"[wiped] ui/{f}")

# ---------- 2. Remove their <script> tags from index.html ----------
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

for name in ["tool_catalog_loader", "tool_registry", "tool_scripts", "ui_enhancer", "tool_add_bar"]:
    # Match with or without ?v= cache bust
    html = re.sub(
        r'<script src="/ui/' + name + r'\.js[^"]*"></script>\s*',
        '',
        html
    )

# ---------- 3. Remove any OLD inline throttler if present ----------
html = re.sub(
    r'<script id="ws-tool-inline">.*?</script>',
    '',
    html,
    flags=re.DOTALL
)

# ---------- 4. Inject ONE inline script with hard throttle ----------
inline = '''<script id="ws-tool-inline">
(function() {
  'use strict';
  // Hard throttle: block repeated calls to /api/tools/* from ANY source
  var originalFetch = window.fetch;
  var lastCall = {};
  var MIN_INTERVAL = 8000; // 8 seconds between identical calls
  var blockCount = {};

  window.fetch = function(url, opts) {
    var u = String(url || '');
    // Throttle tool endpoints
    if (u.indexOf('/api/tools/catalog') !== -1 || u.indexOf('/api/tools/list') !== -1) {
      var now = Date.now();
      if (lastCall[u] && (now - lastCall[u]) < MIN_INTERVAL) {
        blockCount[u] = (blockCount[u] || 0) + 1;
        if (blockCount[u] % 20 === 1) {
          console.warn('[ws-throttle] blocked ' + blockCount[u] + ' duplicate call to ' + u);
        }
        return Promise.resolve(new Response('{"tools":[],"_throttled":true}', {
          status: 200, headers: {'Content-Type': 'application/json'}
        }));
      }
      lastCall[u] = now;
    }
    return originalFetch.apply(this, arguments);
  };

  // Expose helper functions used by the UI buttons
  window.loadToolsCatalog = function() {
    var box = document.getElementById('toolsCatalogContainer');
    if (!box) return;
    box.innerHTML = '<em>Loading…</em>';
    fetch('/api/tools/catalog').then(function(r){ return r.json(); }).then(function(d){
      var tools = (d.tools || []).sort(function(a, b) {
        var ac = a.status === 'cloned' ? 0 : 1;
        var bc = b.status === 'cloned' ? 0 : 1;
        return ac - bc || String(a.name).localeCompare(String(b.name));
      });
      if (!tools.length) { box.innerHTML = '<em>No tools registered.</em>'; return; }
      box.innerHTML = '<div style="max-height:55vh;overflow-y:auto;">' + tools.map(function(t){
        var n = String(t.name || '').replace(/[<>"]/g, '');
        var s = String(t.status || 'registered');
        var c = s === 'cloned' ? '#10b981' : '#f59e0b';
        return '<div style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
               '<span>🧩 <b>' + n + '</b></span>' +
               '<span style="color:' + c + ';font-size:12px;">' + s + '</span></div>';
      }).join('') + '</div>';
    }).catch(function(e){ box.innerHTML = 'Error: ' + e.message; });
  };

  window.registryLoadTools = function() {
    var list = document.getElementById('registry-list');
    if (!list) return;
    list.innerHTML = '<em>Loading…</em>';
    fetch('/api/tools/list').then(function(r){ return r.json(); }).then(function(d){
      var tools = d.tools || [];
      if (!tools.length) { list.innerHTML = '<em>No tools registered.</em>'; return; }
      list.innerHTML = tools.map(function(t){
        var n = String(t.name || '').replace(/[<>"]/g, '');
        var s = String(t.status || 'registered');
        var c = s === 'cloned' ? '#10b981' : '#f59e0b';
        return '<div class="toggle-row" data-name="' + n + '" style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
               '<div><b>' + n + '</b> <span style="color:' + c + ';font-size:11px;">' + s + '</span></div>' +
               '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:4px 12px;font-size:12px;" onclick="registryRemoveTool(\\'' + n + '\\')">Remove</button>' +
               '</div>';
      }).join('');
    }).catch(function(e){ list.innerHTML = 'Error: ' + e.message; });
  };

  window.registryAddTool = function() {
    var inp = document.getElementById('registry-url-input');
    var st = document.getElementById('registry-status');
    var url = (inp.value || '').trim();
    if (!url) { st.textContent = '⚠ Enter URL'; return; }
    st.textContent = '⏳ Cloning...';
    fetch('/api/tools/add', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({url:url})})
      .then(function(r){ return r.json(); })
      .then(function(d){ st.textContent = '✅ ' + d.status; inp.value = ''; window.registryLoadTools(); })
      .catch(function(e){ st.textContent = '❌ ' + e.message; });
  };

  window.registryRemoveTool = function(name) {
    if (!confirm('Remove ' + name + '?')) return;
    fetch('/api/tools/remove', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name:name, delete_files:false})})
      .then(function(){ window.registryLoadTools(); });
  };

  window.registryFilter = function() {
    var q = (document.getElementById('registry-filter').value || '').toLowerCase();
    document.querySelectorAll('#registry-list .toggle-row').forEach(function(row){
      row.style.display = row.textContent.toLowerCase().indexOf(q) !== -1 ? '' : 'none';
    });
  };

  // Only load on explicit nav clicks — never on DOM mutation
  document.addEventListener('click', function(e){
    var nav = e.target.closest('.nav-item');
    if (!nav) return;
    var t = (nav.dataset || {}).target;
    if (t === 'panel-tools') setTimeout(window.loadToolsCatalog, 150);
    if (t === 'panel-registry') setTimeout(window.registryLoadTools, 150);
  }, true);

  console.log('[WS Tools] Inline script active — hard throttle 8s');
})();
</script>'''

# Insert right before </body>
html = html.replace('</body>', inline + '\n</body>', 1)

# Sanity check
count = html.count('<div id="panel-')
print(f"[panels] {count}")

p.write_text(html, encoding="utf-8")
print("[index.html] inline tool script injected")
