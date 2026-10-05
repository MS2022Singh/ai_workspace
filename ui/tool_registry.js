// Passive tool registry — loads ONLY on explicit user action. No polling, no observers.
(function() {
  'use strict';
  const API = window.location.origin;
  let loadedOnce = false;

  window.registryLoadTools = async function() {
    const list = document.getElementById('registry-list');
    if (!list) return;
    list.innerHTML = '<em>Loading…</em>';
    try {
      const r = await fetch(API + '/api/tools/list', { cache: 'no-store' });
      const d = await r.json();
      if (!d.tools || d.tools.length === 0) {
        list.innerHTML = '<em>No tools registered yet.</em>';
        return;
      }
      list.innerHTML = d.tools.map(t => {
        const safeName = String(t.name || '').replace(/[<>"]/g, '');
        const status = String(t.status || 'registered');
        const isCloned = status === 'cloned';
        const badgeColor = isCloned ? '#10b981' : '#f59e0b';
        const badgeText = isCloned ? '✓ cloned' : '⚠ registered';
        return '<div class="toggle-row" data-name="' + safeName + '" ' +
               'style="display:flex;justify-content:space-between;align-items:center;padding:10px 4px;border-bottom:1px solid #1e293b;">' +
               '<div><b>' + safeName + '</b> <span style="color:' + badgeColor + ';font-size:11px;">' + badgeText + '</span></div>' +
               '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:5px 14px;font-size:12px;" ' +
               'onclick="registryRemoveTool(\'' + safeName.replace(/'/g, "\\'") + '\')">Remove</button>' +
               '</div>';
      }).join('');
      loadedOnce = true;
    } catch (e) {
      list.innerHTML = 'Error: ' + e.message;
    }
  };

  window.registryAddTool = async function() {
    const inp = document.getElementById('registry-url-input');
    const status = document.getElementById('registry-status');
    const url = (inp.value || '').trim();
    if (!url) { status.textContent = '⚠ Enter a URL first.'; return; }
    if (!url.startsWith('http')) { status.textContent = '⚠ Must start with http.'; return; }
    status.textContent = '⏳ Cloning (may take 10-60s)...';
    status.style.color = '#94a3b8';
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
      window.registryLoadTools();
    } catch (e) {
      status.textContent = '❌ ' + e.message;
      status.style.color = '#ef4444';
    }
  };

  window.registryRemoveTool = async function(name) {
    if (!confirm('Remove "' + name + '" from the registry?')) return;
    await fetch(API + '/api/tools/remove', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ name: name, delete_files: false })
    });
    window.registryLoadTools();
  };

  window.registryFilter = function() {
    const q = (document.getElementById('registry-filter').value || '').toLowerCase();
    document.querySelectorAll('#registry-list .toggle-row').forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  };

  // ONE passive event listener — fires only on explicit click
  function boot() {
    document.addEventListener('click', function(e) {
      const navItem = e.target.closest('.nav-item');
      if (navItem && navItem.getAttribute('data-target') === 'panel-registry' && !loadedOnce) {
        setTimeout(() => window.registryLoadTools(), 300);
      }
    });
    console.log('[Tool Registry] Passive mode — loads only on panel click, no polling');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
