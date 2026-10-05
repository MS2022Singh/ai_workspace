(function() {
  'use strict';
  const API = window.location.origin;

  window.wsApplyImageEdit = async function() {
    const fileInput = document.getElementById('ws-img-editor-file');
    const out = document.getElementById('ws-image-editor-out');
    if (!fileInput || !fileInput.files[0]) {
      out.innerHTML = '<span style="color:#f59e0b;">⚠ Select an image first.</span>';
      return;
    }
    out.innerHTML = '<span style="color:#94a3b8;">⏳ Processing…</span>';

    const fd = new FormData();
    fd.append('file', fileInput.files[0]);
    fd.append('width', document.getElementById('ws-img-w').value);
    fd.append('height', document.getElementById('ws-img-h').value);
    fd.append('rotate', document.getElementById('ws-img-rotate').value);
    fd.append('filter_name', document.getElementById('ws-img-filter').value);
    fd.append('brightness', document.getElementById('ws-img-bright').value);
    fd.append('contrast', document.getElementById('ws-img-contrast').value);

    try {
      const r = await fetch(API + '/api/image/edit', { method: 'POST', body: fd });
      const d = await r.json();
      if (d.status === 'success') {
        out.innerHTML = '<img src="' + d.image + '" style="max-width:400px;border-radius:8px;display:block;margin-bottom:8px;">' +
          '<a href="' + d.download_url + '" download style="color:#10b981;font-size:12px;">⬇️ Download (' + d.size_bytes + ' bytes)</a>';
      } else {
        out.innerHTML = '<span style="color:#ef4444;">❌ ' + (d.response || 'error') + '</span>';
      }
    } catch (e) {
      out.innerHTML = '<span style="color:#ef4444;">❌ ' + e.message + '</span>';
    }
  };

  window.wsApplyVideoEdit = async function() {
    const fileInput = document.getElementById('ws-video-editor-file');
    const out = document.getElementById('ws-video-editor-out');
    if (!fileInput || !fileInput.files[0]) {
      out.innerHTML = '<span style="color:#f59e0b;">⚠ Select a video first.</span>';
      return;
    }
    out.innerHTML = '<span style="color:#94a3b8;">⏳ Processing (requires FFmpeg — may take 30-120s)…</span>';

    const fd = new FormData();
    fd.append('file', fileInput.files[0]);
    fd.append('trim_start', document.getElementById('ws-vid-start').value);
    fd.append('trim_end', document.getElementById('ws-vid-end').value);
    fd.append('resolution', document.getElementById('ws-vid-res').value);
    fd.append('subtitles', document.getElementById('ws-vid-subs').value);

    try {
      const r = await fetch(API + '/api/video/edit', { method: 'POST', body: fd });
      const d = await r.json();
      if (d.status === 'success') {
        out.innerHTML = '✅ ' + d.response + '<br><a href="' + d.download_url + '" download style="color:#10b981;font-size:12px;">⬇️ Download</a>';
      } else {
        out.innerHTML = '<span style="color:#ef4444;">❌ ' + (d.response || 'error') + '</span>';
      }
    } catch (e) {
      out.innerHTML = '<span style="color:#ef4444;">❌ ' + e.message + '</span>';
    }
  };

  console.log('[Editors] Ready');
})();
