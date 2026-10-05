from pathlib import Path
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Add a helper script that shows "Processing" and handles long requests
helper = """
<script>
// Show "thinking" state for long LLM calls
(function(){
  const origFetch = window.fetch;
  window.fetch = async function(...args) {
    const url = String(args[0] || '');
    const isLLMCall = url.includes('/api/chat') || url.includes('/api/research') ||
                      url.includes('/api/debate') || url.includes('/api/code') ||
                      url.includes('/api/business') || url.includes('/api/video') ||
                      url.includes('/api/audio') || url.includes('/api/workflow');

    let loader = null;
    if (isLLMCall) {
      loader = document.createElement('div');
      loader.id = 'ws-loader';
      loader.style.cssText = 'position:fixed;bottom:80px;left:50%;transform:translateX(-50%);' +
        'background:#1e40af;color:white;padding:10px 24px;border-radius:8px;font-family:system-ui;' +
        'z-index:99999;box-shadow:0 10px 30px rgba(0,0,0,0.5);display:flex;align-items:center;gap:10px;';
      loader.innerHTML = '<span style="display:inline-block;animation:spin 1s linear infinite;">⏳</span> ' +
        '<span>Processing (local model — may take 30-180s)...</span>' +
        '<style>@keyframes spin{from{transform:rotate(0)}to{transform:rotate(360deg)}}</style>';
      document.body.appendChild(loader);
    }

    try {
      const response = await origFetch.apply(this, args);
      return response;
    } finally {
      if (loader) setTimeout(() => loader.remove(), 200);
    }
  };
})();
</script>
"""

if 'id="ws-loader"' not in html:
    html = html.replace('</body>', helper + '\n</body>')
    p.write_text(html, encoding="utf-8")
    print("✅ Added 'Processing...' indicator to index.html")
else:
    print("SKIP: loader already present")
