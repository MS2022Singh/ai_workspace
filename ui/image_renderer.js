(function() {
  'use strict';

  function renderImages() {
    const boxes = document.querySelectorAll('.output-box, .result-box, .response-box, [class*="output"], [class*="result"], [class*="response"]');
    boxes.forEach(box => {
      if (box.dataset.wsImgRendered) return;
      const txt = (box.innerText || '').trim();
      if (txt.startsWith('data:image/') && txt.length > 500) {
        console.log('[WS-IMG] Found base64 image in box, rendering...');
        const img = document.createElement('img');
        img.src = txt;
        img.style.cssText = 'max-width:100%;border-radius:12px;margin-top:12px;display:block;';
        box.innerHTML = '';
        box.appendChild(img);
        box.dataset.wsImgRendered = '1';
      }
    });
  }

  // Hook fetch for /api/image and /api/generate/image
  const _fetch = window.fetch;
  window.fetch = async function(...args) {
    const res = await _fetch.apply(this, args);
    const url = String(args[0] || '');
    if (url.includes('/api/image') || url.includes('/api/generate/image')) {
      try {
        const clone = res.clone();
        const data = await clone.json();
        console.log('[WS-IMG] API returned:', Object.keys(data));
        if (data && data.image && data.image.startsWith('data:image')) {
          setTimeout(() => {
            // Find ALL elements that mention "Image generated" and replace with actual img
            const all = document.querySelectorAll('div');
            let found = false;
            all.forEach(el => {
              if (el.dataset.wsImgRendered) return;
              const t = (el.innerText || '').trim();
              if (t === 'Image generated successfully.' ||
                  t === '✓ Image generated successfully.' ||
                  (t.includes('Image generated') && t.length < 100)) {
                const img = document.createElement('img');
                img.src = data.image;
                img.style.cssText = 'max-width:100%;border-radius:12px;margin-top:12px;display:block;';
                el.innerHTML = '';
                el.appendChild(img);
                el.dataset.wsImgRendered = '1';
                found = true;
                console.log('[WS-IMG] ✓ Image rendered!');
              }
            });
            if (!found) {
              // Fallback: append at the top of the visible panel
              const panel = document.querySelector('.view-panel.active');
              if (panel) {
                const img = document.createElement('img');
                img.src = data.image;
                img.style.cssText = 'max-width:80%;border-radius:12px;margin:20px auto;display:block;';
                panel.insertBefore(img, panel.firstChild);
                console.log('[WS-IMG] ✓ Image rendered (panel fallback)');
              }
            }
          }, 300);
        }
      } catch(e) { console.log('[WS-IMG] Parse error:', e.message); }
    }
    return res;
  };

  const obs = new MutationObserver(() => setTimeout(renderImages, 400));
  function boot() {
    obs.observe(document.body, { childList: true, subtree: true });
    setTimeout(renderImages, 800);
    console.log('[WS] Image renderer v2 active — watches for base64');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
