from pathlib import Path
import re

# ---------- 1. Delete every custom JS that could loop ----------
LOOP_PRONE = [
    "ui/tool_catalog_loader.js",
    "ui/tool_registry.js",
    "ui/ui_enhancer.js",
]
for f in LOOP_PRONE:
    p = Path(f)
    if p.exists():
        p.write_text("/* disabled during loop investigation */\n", encoding="utf-8")
        print(f"[cleared] {f}")

# ---------- 2. Build ONE combined catalog+registry script ----------
combined = r'''(function() {
  'use strict';
  const API = window.location.origin;
  let loading = false;
  let lastRun = 0;

  // ---- TOOL HUB CATALOG ----
  async function loadCatalog() {
    const box = document.getElementById('toolsCatalogContainer');
    if (!box) return false;
    if (loading) return false;
    if (Date.now() - lastRun < 5000) return false;
    loading = true; lastRun = Date.now();
    box.innerHTML = '<em style="color:#94a3b8;">Loading…</em>';
    try {
      const r = await fetch(API + '/api/tools/catalog');
      const d = await r.json();
      const tools = (d.tools || []).slice().sort((a,b) => {
        const ac = a.status === 'cloned' ? 0 : 1;
        const bc = b.status === 'cloned' ? 0 : 1;
        return ac - bc || String(a.name).localeCompare(String(b.name));
      });
      if (!tools.length) {
        box.innerHTML = '<em style="color:#94a3b8;">No tools registered. Use Tool Registry panel.</em>';
        return true;
      }
      box.innerHTML = '<div style="max-height:55vh;overflow-y:auto;padding-right:6px;">' +
        tools.map(t => {
          const n = String(t.name || '').replace(/[<>"]/g, '');
          const s = String(t.status || 'registered');
          const c = s === 'cloned' ? '#10b981' : '#f59e0b';
          return '<div style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
                 '<span>🧩 <b>' + n + '</b></span><span style="color:' + c + ';font-size:12px;">' + s + '</span></div>';
        }).join('') + '</div>';
      return true;
    } catch (e) {
      box.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
      return false;
    } finally {
      loading = false;
    }
  }
  window.loadToolsCatalog = loadCatalog;

  // ---- TOOL REGISTRY LIST ----
  async function loadRegistry() {
    const list = document.getElementById('registry-list');
    if (!list) return false;
    if (loading) return false;
    if (Date.now() - lastRun < 5000) return false;
    loading = true; lastRun = Date.now();
    list.innerHTML = '<em>Loading…</em>';
    try {
      const r = await fetch(API + '/api/tools/list');
      const d = await r.json();
      const tools = d.tools || [];
      if (!tools.length) {
        list.innerHTML = '<em>No tools registered. Add one above.</em>';
        return true;
      }
      list.innerHTML = tools.map(t => {
        const n = String(t.name || '').replace(/[<>"]/g, '');
        const s = String(t.status || 'registered');
        const c = s === 'cloned' ? '#10b981' : '#f59e0b';
        return '<div class="toggle-row" data-name="' + n + '" style="display:flex;justify-content:space-between;align-items:center;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
               '<div><b>' + n + '</b> <span style="color:' + c + ';font-size:11px;">' + s + '</span></div>' +
               '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:4px 12px;font-size:12px;" ' +
               'onclick="registryRemoveTool(\'' + n.replace(/'/g, "\\'") + '\')">Remove</button>' +
               '</div>';
      }).join('');
      return true;
    } catch (e) {
      list.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
      return false;
    } finally {
      loading = false;
    }
  }
  window.registryLoadTools = loadRegistry;

  window.registryAddTool = async function() {
    const inp = document.getElementById('registry-url-input');
    const status = document.getElementById('registry-status');
    const url = (inp.value || '').trim();
    if (!url) { status.textContent = '⚠ Enter a URL first.'; status.style.color = '#f59e0b'; return; }
    status.textContent = '⏳ Cloning and registering…'; status.style.color = '#94a3b8';
    try {
      const r = await fetch(API + '/api/tools/add', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ url })
      });
      const d = await r.json();
      status.textContent = '✅ ' + d.status + (d.detail ? ' — ' + d.detail : '');
      status.style.color = '#10b981';
      inp.value = '';
      lastRun = 0; // force refresh
      loadRegistry();
    } catch (e) {
      status.textContent = '❌ ' + e.message; status.style.color = '#ef4444';
    }
  };

  window.registryRemoveTool = async function(name) {
    if (!confirm('Remove "' + name + '"?')) return;
    await fetch(API + '/api/tools/remove', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ name: name, delete_files: false })
    });
    lastRun = 0;
    loadRegistry();
  };

  window.registryFilter = function() {
    const q = (document.getElementById('registry-filter').value || '').toLowerCase();
    document.querySelectorAll('#registry-list .toggle-row').forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  };

  // ---- Click handler: ONLY trigger on explicit nav clicks ----
  document.body.addEventListener('click', function(e) {
    const nav = e.target.closest('.nav-item');
    if (!nav || !nav.dataset) return;
    const t = nav.dataset.target;
    if (t === 'panel-tools') setTimeout(loadCatalog, 100);
    if (t === 'panel-registry') setTimeout(loadRegistry, 100);
  }, true);

  // ---- Explicit refresh button (in Tool Hub) ----
  document.body.addEventListener('click', function(e) {
    if (e.target.id === 'refresh-tools-btn' || e.target.textContent.indexOf('Refresh Catalog') !== -1) {
      lastRun = 0;
      loadCatalog();
    }
  }, true);

  console.log('[Tool Scripts] Combined, throttle=5s, click-only');
})();
'''

Path("ui/tool_scripts.js").write_text(combined, encoding="utf-8")
print("[wrote] ui/tool_scripts.js")

# ---------- 3. Edit index.html: remove all old script tags, add ONE fresh ----------
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove all old script tags for tools scripts
for name in ["tool_catalog_loader", "tool_registry", "tool_add_bar"]:
    for pat in [
        '<script src="/ui/' + name + '.js"></script>\n',
        '<script src="/ui/' + name + '.js"></script>',
    ]:
        html = html.replace(pat, '')

# Add the new one with cache-bust query param
CACHE_BUST = '?v=' + str(int(__import__("time").time()))
new_tag = '<script src="/ui/tool_scripts.js' + CACHE_BUST + '"></script>'

if 'tool_scripts.js' not in html:
    html = html.replace('</body>', new_tag + '\n</body>', 1)
    print("[added] tool_scripts.js with cache-bust")

# Also cache-bust the OTHER scripts so browser refetches them
for name in ["action_toolbar", "image_renderer", "scroll_repair", "json_unwrapper", "chat_attach_menu", "editors", "ui_enhancer"]:
    html = html.replace(
        '<script src="/ui/' + name + '.js"></script>',
        '<script src="/ui/' + name + '.js' + CACHE_BUST + '"></script>'
    )

p.write_text(html, encoding="utf-8")
print("[index.html] script tags updated")

# Sanity check
count = html.count('<div id="panel-')
print("[panels] " + str(count))
