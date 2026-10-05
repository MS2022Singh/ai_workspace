(function() {
  'use strict';

  function injectCSS() {
    if (document.getElementById('ws-scroll-final')) return;
    const s = document.createElement('style');
    s.id = 'ws-scroll-final';
    s.textContent = `
      /* Only make .view-panel scrollable — leave the app shell alone */
      .view-panel {
        max-height: calc(100vh - 130px) !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
      }
      .view-panel .content-area {
        padding-bottom: 60px !important;
      }
      /* Sidebar scrolls on its own */
      aside .nav-list, aside {
        overflow-y: auto !important;
      }
      /* Dark scrollbars */
      ::-webkit-scrollbar { width: 10px; height: 10px; }
      ::-webkit-scrollbar-track { background: #0b1220; }
      ::-webkit-scrollbar-thumb { background: #334155; border-radius: 5px; }
      ::-webkit-scrollbar-thumb:hover { background: #475569; }
      /* Tool list gets its own internal scroll */
      #registry-list {
        max-height: 50vh !important;
        overflow-y: auto !important;
        padding-right: 6px;
      }
    `;
    document.head.appendChild(s);
    console.log('[WS] Clean scroll active');
  }

  function boot() {
    injectCSS();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
