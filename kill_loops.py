from pathlib import Path

# ---- Replace tool_catalog_loader.js with a loop-free version ----
Path("ui/tool_catalog_loader.js").write_text('''(function() {
  'use strict';
  const API = window.location.origin;
  let lastLoad = 0;
  let isLoading = false;

  async function loadCatalog() {
    const now = Date.now();
    // Throttle: max once every 3 seconds
    if (now - lastLoad < 3000 || isLoading) return;
    lastLoad = now;

    const box = document.getElementById('toolsCatalogContainer');
    if (!box) return;
    isLoading = true;
    try {
      const r = await fetch(API + '/api/tools/catalog');
      const d = await r.json();
      const tools = d.tools || [];
      if (tools.length === 0) {
        box.innerHTML = '<em style="color:#94a3b8;">No tools yet. Add via Tool Registry panel.</em>';
        return;
      }
      // Sort cloned first, then registered
      tools.sort((a, b) => {
        const ac = a.status === 'cloned' ? 0 : 1;
        const bc = b.status === 'cloned' ? 0 : 1;
        return ac - bc || a.name.localeCompare(b.name);
      });
      let html = '<div style="max-height:55vh;overflow-y:auto;padding-right:6px;">';
      html += tools.map(t => {
        const name = String(t.name || '').replace(/[<>"]/g, '');
        const status = String(t.status || 'registered');
        const color = status === 'cloned' ? '#10b981' : '#f59e0b';
        return '<div style="display:flex;justify-content:space-between;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
               '<span>\\u{1F9E9} <b>' + name + '</b></span>' +
               '<span style="color:' + color + ';font-size:12px;">' + status + '</span>' +
               '</div>';
      }).join('');
      html += '</div>';
      box.innerHTML = html;
    } catch (e) {
      box.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
    } finally {
      isLoading = false;
    }
  }

  window.loadToolsCatalog = loadCatalog;

  // Only load on nav click + once on boot if already visible
  document.body.addEventListener('click', (e) => {
    const nav = e.target.closest('.nav-item');
    if (nav && nav.dataset && nav.dataset.target === 'panel-tools') {
      setTimeout(loadCatalog, 200);
    }
  }, true);

  function boot() {
    const p = document.getElementById('panel-tools');
    if (p && p.classList.contains('active')) setTimeout(loadCatalog, 500);
    // No MutationObserver, no setInterval - loop is dead
    console.log('[Tool Catalog] Loaded (loop-free v2)');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("✅ tool_catalog_loader.js: infinite loop removed (throttle + click-only)")

# ---- Same for tool_registry.js ----
Path("ui/tool_registry.js").write_text('''(function() {
  'use strict';
  const API = window.location.origin;
  let lastLoad = 0;
  let isLoading = false;

  window.registryLoadTools = async function() {
    const now = Date.now();
    if (now - lastLoad < 2000 || isLoading) return;
    lastLoad = now;

    const list = document.getElementById('registry-list');
    if (!list) return;
    isLoading = true;
    list.innerHTML = '<em>Loading\\u2026</em>';
    try {
      const r = await fetch(API + '/api/tools/list');
      const d = await r.json();
      if (!d.tools || d.tools.length === 0) {
        list.innerHTML = '<em>No tools registered. Add one above.</em>';
        return;
      }
      list.innerHTML = d.tools.map(t => {
        const name = String(t.name || '').replace(/[<>"]/g, '');
        const status = String(t.status || 'registered');
        const isCloned = status === 'cloned';
        const color = isCloned ? '#10b981' : '#f59e0b';
        return '<div class="toggle-row" data-name="' + name + '" style="display:flex;justify-content:space-between;align-items:center;padding:8px 4px;border-bottom:1px solid #1e293b;">' +
               '<div><b>' + name + '</b> <span style="color:' + color + ';font-size:11px;">' + status + '</span></div>' +
               '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:4px 12px;font-size:12px;" ' +
               'onclick="registryRemoveTool(\\'' + name.replace(/'/g, "\\\\'") + '\\')">Remove</button>' +
               '</div>';
      }).join('');
    } catch (e) {
      list.innerHTML = '<em style="color:#ef4444;">Error: ' + e.message + '</em>';
    } finally {
      isLoading = false;
    }
  };

  window.registryAddTool = async function() {
    const inp = document.getElementById('registry-url-input');
    const status = document.getElementById('registry-status');
    const url = (inp.value || '').trim();
    if (!url) { status.textContent = '\\u26A0 Enter a URL first.'; status.style.color = '#f59e0b'; return; }
    status.textContent = '\\u23F3 Cloning and registering...'; status.style.color = '#94a3b8';
    try {
      const r = await fetch(API + '/api/tools/add', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ url })
      });
      const d = await r.json();
      status.textContent = '\\u2705 ' + d.status + (d.detail ? ' \\u2014 ' + d.detail : '');
      status.style.color = '#10b981';
      inp.value = '';
      lastLoad = 0; // allow immediate refresh
      window.registryLoadTools();
    } catch (e) {
      status.textContent = '\\u274C ' + e.message;
      status.style.color = '#ef4444';
    }
  };

  window.registryRemoveTool = async function(name) {
    if (!confirm('Remove "' + name + '"?')) return;
    await fetch(API + '/api/tools/remove', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ name: name, delete_files: false })
    });
    lastLoad = 0;
    window.registryLoadTools();
  };

  window.registryFilter = function() {
    const q = (document.getElementById('registry-filter').value || '').toLowerCase();
    document.querySelectorAll('#registry-list .toggle-row').forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  };

  // Only load on click, not on mutations
  document.body.addEventListener('click', (e) => {
    const nav = e.target.closest('.nav-item');
    if (nav && nav.dataset && nav.dataset.target === 'panel-registry') {
      setTimeout(window.registryLoadTools, 200);
    }
  }, true);

  console.log('[Tool Registry] Loaded (loop-free v2)');
})();
''', encoding="utf-8")
print("✅ tool_registry.js: infinite loop removed")
