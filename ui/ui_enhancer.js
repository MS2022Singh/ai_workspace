(function() {
  'use strict';

  // =====================================================
  // 1. Chat "+" attachment menu
  // =====================================================
  const MENU_ITEMS = [
    { icon: '📎', label: 'Attach files / photos', action: 'file' },
    { icon: '📷', label: 'Take a screenshot',     action: 'screenshot' },
    { icon: '🖼️', label: 'Create image',         action: 'image' },
    { icon: '🌐', label: 'Web search',            action: 'websearch' },
    { icon: '🔬', label: 'Deep research',          action: 'research' },
    { icon: '📚', label: 'Feed knowledge',        action: 'memory' },
    { icon: '💻', label: 'Code task',              action: 'coding' },
    { icon: '🎨', label: 'Skills',                 action: 'skills' },
    { icon: '🔌', label: 'Add connector',          action: 'connector' },
    { icon: '🔧', label: 'Add plugins',            action: 'plugins' },
    { icon: '🗑️', label: 'Clear chat',            action: 'clear' },
  ];

  function addChatPlus() {
    const footer = document.querySelector('#panel-chat .input-footer');
    if (!footer || document.getElementById('ws-attach-btn')) return;

    const btn = document.createElement('button');
    btn.id = 'ws-attach-btn';
    btn.innerHTML = '+';
    btn.title = 'Attach / Actions';
    btn.style.cssText = 'background:#1e40af;color:white;border:0;border-radius:6px;padding:9px 16px;cursor:pointer;font-size:18px;margin-right:8px;line-height:1;';
    btn.onclick = (e) => { e.stopPropagation(); toggleMenu(); };

    // Menu
    const menu = document.createElement('div');
    menu.id = 'ws-attach-menu';
    menu.style.cssText = 'display:none;position:absolute;bottom:70px;left:16px;background:#0f172a;border:1px solid #334155;border-radius:10px;padding:8px;z-index:10000;box-shadow:0 20px 40px rgba(0,0,0,0.6);min-width:280px;';
    menu.innerHTML = MENU_ITEMS.map(m =>
      '<div class="ws-am-item" data-action="' + m.action + '">' + m.icon + ' ' + m.label + '</div>'
    ).join('');

    footer.style.position = 'relative';
    footer.insertBefore(menu, footer.firstChild);
    footer.insertBefore(btn, footer.firstChild);

    menu.querySelectorAll('.ws-am-item').forEach(el => {
      el.onclick = () => { handleAction(el.dataset.action); toggleMenu(); };
    });

    // Add CSS
    if (!document.getElementById('ws-am-style')) {
      const s = document.createElement('style');
      s.id = 'ws-am-style';
      s.textContent = '.ws-am-item{padding:10px 14px;border-radius:6px;cursor:pointer;color:#e2e8f0;font-size:13px;transition:background .15s;} .ws-am-item:hover{background:#1e293b;}';
      document.head.appendChild(s);
    }
  }

  function toggleMenu() {
    const m = document.getElementById('ws-attach-menu');
    if (!m) return;
    m.style.display = m.style.display === 'none' ? 'block' : 'none';
  }

  function handleAction(action) {
    const input = document.getElementById('chatInput');
    switch(action) {
      case 'file': {
        const f = document.createElement('input');
        f.type = 'file';
        f.onchange = async () => {
          if (!f.files[0]) return;
          try {
            const txt = await f.files[0].text();
            if (input) input.value = 'Analyze this:\n\n' + txt.substring(0, 2000);
          } catch(e) { alert('Could not read file: ' + e.message); }
        };
        f.click();
        break;
      }
      case 'screenshot':
        alert('Use Windows Snipping Tool (Win+Shift+S), then save and drop the file into the chat input.');
        break;
      case 'clear': {
        const s = document.getElementById('chatStream');
        if (s) s.innerHTML = '';
        break;
      }
      default: {
        const nav = document.querySelector('.nav-item[data-target="panel-' + action + '"]');
        if (nav) nav.click();
        else alert('Panel not found: panel-' + action);
      }
    }
  }

  // =====================================================
  // 2. Image Editor card auto-inject
  // =====================================================
  const IMAGE_EDITOR = `
    <div class="card" id="ws-image-editor">
      <div class="card-title">✏️ Image Editor</div>
      <div style="margin-top:12px;">
        <input type="file" id="ws-img-editor-file" accept="image/*" style="margin-bottom:10px;color:#cbd5e1;font-size:13px;">
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
          <label style="color:#94a3b8;font-size:12px;">Width <input type="number" id="ws-img-w" value="512" style="width:70px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
          <label style="color:#94a3b8;font-size:12px;">Height <input type="number" id="ws-img-h" value="512" style="width:70px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
          <label style="color:#94a3b8;font-size:12px;">Rotate <select id="ws-img-rotate" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label>
          <label style="color:#94a3b8;font-size:12px;">Filter <select id="ws-img-filter" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option value="none">None</option><option value="grayscale">Grayscale</option><option value="sepia">Sepia</option><option value="blur">Blur</option><option value="sharpen">Sharpen</option><option value="invert">Invert</option></select></label>
          <label style="color:#94a3b8;font-size:12px;">Bright <input type="range" id="ws-img-bright" min="50" max="150" value="100"></label>
          <label style="color:#94a3b8;font-size:12px;">Contrast <input type="range" id="ws-img-contrast" min="50" max="150" value="100"></label>
        </div>
        <button class="btn-action" onclick="wsApplyImageEdit()">✏️ Apply Edit</button>
        <div id="ws-image-editor-out" style="margin-top:12px;"></div>
      </div>
    </div>`;

  function addImageEditor() {
    const panel = document.getElementById('panel-image');
    if (!panel || document.getElementById('ws-image-editor')) return;
    const ca = panel.querySelector('.content-area');
    if (ca) ca.insertAdjacentHTML('beforeend', IMAGE_EDITOR);
  }

  // =====================================================
  // 3. Video Editor card auto-inject
  // =====================================================
  const VIDEO_EDITOR = `
    <div class="card" id="ws-video-editor">
      <div class="card-title">🎬 Video Editor</div>
      <div style="margin-top:12px;">
        <input type="file" id="ws-video-editor-file" accept="video/*" style="margin-bottom:10px;color:#cbd5e1;font-size:13px;">
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
          <label style="color:#94a3b8;font-size:12px;">Start (s) <input type="number" id="ws-vid-start" value="0" style="width:60px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
          <label style="color:#94a3b8;font-size:12px;">End (s) <input type="number" id="ws-vid-end" value="10" style="width:60px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
          <label style="color:#94a3b8;font-size:12px;">Res <select id="ws-vid-res" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option>1920x1080</option><option>1280x720</option><option>854x480</option></select></label>
        </div>
        <textarea id="ws-vid-subs" placeholder="Subtitles (SRT format)" style="width:100%;min-height:70px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:8px;font-family:monospace;font-size:12px;box-sizing:border-box;"></textarea>
        <div style="margin-top:10px;"><button class="btn-action" onclick="wsApplyVideoEdit()">🎬 Apply Edit</button></div>
        <div id="ws-video-editor-out" style="margin-top:12px;color:#94a3b8;font-size:12px;"><em>Requires FFmpeg installed.</em></div>
      </div>
    </div>`;

  function addVideoEditor() {
    const panel = document.getElementById('panel-video');
    if (!panel || document.getElementById('ws-video-editor')) return;
    const ca = panel.querySelector('.content-area');
    if (ca) ca.insertAdjacentHTML('beforeend', VIDEO_EDITOR);
  }

  // =====================================================
  // 4. Boot: keep injecting as DOM mutates
  // =====================================================
  function tick() {
    addChatPlus();
    addImageEditor();
    addVideoEditor();
  }

  const obs = new MutationObserver(() => setTimeout(tick, 200));
  function boot() {
    obs.observe(document.body, { childList: true, subtree: true });
    setTimeout(tick, 500);
    setTimeout(tick, 1500);
    console.log('[UI Enhancer] Active — chat +, image editor, video editor');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  // Close chat menu when clicking outside
  document.addEventListener('click', (e) => {
    const m = document.getElementById('ws-attach-menu');
    if (m && !m.contains(e.target) && e.target.id !== 'ws-attach-btn') m.style.display = 'none';
  });
})();
