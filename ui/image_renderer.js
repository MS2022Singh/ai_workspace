(function() {
  'use strict';
  // Only touch #out-image and #panel-image — never any other panel.
  function renderInImagePanel() {
    var box = document.getElementById('out-image');
    if (!box) return;
    // Any text that is a base64 image URI?
    var txt = (box.textContent || '').trim();
    if (txt.indexOf('data:image/') === 0 && txt.length > 500) {
      var img = document.createElement('img');
      img.src = txt;
      img.style.cssText = 'max-width:100%;border-radius:8px;margin-top:10px;display:block;';
      box.innerHTML = '';
      box.appendChild(img);
      return;
    }
    // Also convert any <a> with data: href
    box.querySelectorAll('a[href^="data:image"]').forEach(function(a){
      if (box.dataset.wsImgRendered) return;
      var img = document.createElement('img');
      img.src = a.getAttribute('href');
      img.style.cssText = 'max-width:100%;border-radius:8px;margin-top:10px;display:block;';
      box.appendChild(img);
      box.dataset.wsImgRendered = '1';
    });
  }

  // Intercept image API responses (real-time injection into the image panel only)
  var _f = window.fetch;
  window.fetch = function() {
    var url = String(arguments[0] || '');
    var p = _f.apply(this, arguments);
    if (url.indexOf('/api/image') !== -1 || url.indexOf('/api/generate/image') !== -1) {
      p.then(function(res){
        return res.clone().json();
      }).then(function(d){
        if (!d || !d.image || d.image.indexOf('data:image') !== 0) return;
        var box = document.getElementById('out-image');
        if (!box) return;
        box.innerHTML = '<img src="'+d.image+'" style="max-width:100%;max-height:560px;border-radius:8px;display:block;">'+
          '<div style="margin-top:8px;"><a href="'+d.image+'" download="generated.png" style="color:#10b981;font-size:13px;">Download</a></div>';
      }).catch(function(){});
    }
    return p;
  };

  function boot() {
    setTimeout(renderInImagePanel, 800);
    setTimeout(renderInImagePanel, 2000);
    console.log('[WS] Image renderer v6 — restricted to #out-image');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
