(function() {
  'use strict';
  const API = window.location.origin;

  window.wsToggleAttachMenu = function(ev) {
    ev.stopPropagation();
    const m = document.getElementById('ws-attach-menu');
    if (!m) return;
    m.style.display = m.style.display === 'none' ? 'block' : 'none';
  };

  document.addEventListener('click', (e) => {
    const m = document.getElementById('ws-attach-menu');
    if (m && !m.contains(e.target) && e.target.id !== 'ws-attach-btn') {
      m.style.display = 'none';
    }
  });

  window.wsAttachAction = function(action) {
    const m = document.getElementById('ws-attach-menu');
    if (m) m.style.display = 'none';
    const input = document.getElementById('chatInput');

    switch(action) {
      case 'file': {
        const f = document.createElement('input');
        f.type = 'file';
        f.onchange = async () => {
          if (!f.files[0]) return;
          const txt = await f.files[0].text();
          if (input) input.value = 'Analyze this content:\n\n' + txt.substring(0, 2000);
        };
        f.click();
        break;
      }
      case 'screenshot': {
        alert('Screenshot: use Windows Snipping Tool (Win+Shift+S), then paste the saved file into the File panel.');
        break;
      }
      case 'image': {
        document.querySelector('.nav-item[data-target="panel-image"]')?.click();
        break;
      }
      case 'websearch': {
        document.querySelector('.nav-item[data-target="panel-web"]')?.click();
        break;
      }
      case 'research': {
        document.querySelector('.nav-item[data-target="panel-research"]')?.click();
        break;
      }
      case 'memory': {
        document.querySelector('.nav-item[data-target="panel-memory"]')?.click();
        break;
      }
      case 'code': {
        document.querySelector('.nav-item[data-target="panel-coding"]')?.click();
        break;
      }
      case 'clear': {
        const stream = document.getElementById('chatStream');
        if (stream) stream.innerHTML = '';
        break;
      }
    }
  };

  // Styles for menu items
  const style = document.createElement('style');
  style.textContent = `
    .ws-am-item {
      padding: 10px 14px;
      border-radius: 6px;
      cursor: pointer;
      color: #e2e8f0;
      font-size: 13px;
      transition: background 0.15s;
    }
    .ws-am-item:hover {
      background: #1e293b;
    }
  `;
  document.head.appendChild(style);

  console.log('[Chat Attach Menu] Ready');
})();
