from pathlib import Path

catalogJS = '''
(function() {
  'use strict';
  const API = window.location.origin;

  async function loadCatalog() {
    const box = document.getElementById('toolsCatalogContainer');
    if (!box) return;
    box.innerHTML = '<em>Loading catalog…</em>';
    try {
      const r = await fetch(API + '/api/tools/catalog');
      const d = await r.json();
      const tools = d.tools || [];
      if (tools.length === 0) {
        box.innerHTML = '<em>No tools registered. Add one via 🔧 Tool Registry panel.</em>';
        return;
      }
      box.innerHTML = tools.map(t => {
        const name = String(t.name || '').replace(/[<>"]/g, '');
        const status = String(t.status || 'registered');
        const isCloned = status === 'cloned';
        const color = isCloned ? '#10b981' : '#f59e0b';
        return '<div style="display:flex;justify-content:space-between;padding:10px 4px;border-bottom:1px solid #1e293b;">' +
               '<span>🧩 <b>' + name + '</b></span>' +
               '<span style="color:' + color + ';font-size:12px;">' + status + '</span>' +
               '</div>';
      }).join('');
    } catch (e) {
      box.innerHTML = 'Error: ' + e.message;
    }
  }

  // Expose for the Refresh button
  window.loadToolsCatalog = loadCatalog;

  function panelActive() {
    const p = document.getElementById('panel-tools');
    return p && p.classList.contains('active');
  }

  // Auto-load when Tool Hub becomes active
  const obs = new MutationObserver(() => {
    if (panelActive()) {
      const box = document.getElementById('toolsCatalogContainer');
      if (box && (!box.innerHTML || box.innerHTML.includes('Loading'))) {
        loadCatalog();
      }
    }
  });

  // Click delegation
  document.body.addEventListener('click', (e) => {
    const nav = e.target.closest('.nav-item');
    if (nav && nav.dataset && nav.dataset.target === 'panel-tools') {
      setTimeout(loadCatalog, 300);
    }
  }, true);

  function boot() {
    obs.observe(document.body, { childList: true, subtree: true });
    // Watchdog: every 2s, if Tool Hub is active and catalog is empty, load it
    setInterval(() => {
      if (panelActive()) {
        const box = document.getElementById('toolsCatalogContainer');
        if (box && !box.innerHTML.trim()) loadCatalog();
      }
    }, 2000);
    console.log('[Tool Hub Catalog] Ready');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
'''

Path("ui/tool_catalog_loader.js").write_text(catalogJS, encoding="utf-8")
print("✅ Wrote: ui/tool_catalog_loader.js")

# Inject into index.html
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
if "tool_catalog_loader.js" not in html:
    html = html.replace("</body>", '<script src="/ui/tool_catalog_loader.js"></script>\n</body>', 1)
    p.write_text(html, encoding="utf-8")
    print("✅ Injected")
else:
    print("SKIP: already injected")
