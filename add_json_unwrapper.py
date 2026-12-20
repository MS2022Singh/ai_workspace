from pathlib import Path

unwrapJS = '''
(function() {
  'use strict';

  // Keys to try when unwrapping a JSON response object
  const RESPONSE_KEYS = ['response', 'result', 'report', 'output', 'storyboard', 'content', 'text', 'message', 'answer', 'data'];

  function unwrap(value) {
    if (value == null) return value;

    // If it's a JSON string that parses to an object, recurse
    if (typeof value === 'string') {
      const t = value.trim();
      if ((t.startsWith('{') && t.endsWith('}')) || (t.startsWith('[') && t.endsWith(']'))) {
        try {
          const parsed = JSON.parse(t);
          if (typeof parsed === 'object') return unwrap(parsed);
        } catch (e) { /* not JSON, return as-is */ }
      }
      return value;
    }

    // If it's an object, try known keys
    if (typeof value === 'object') {
      // Filter out internal metadata
      const obj = { ...value };
      delete obj.mode_used;
      delete obj.rag_context_used;
      delete obj.context_chars;
      delete obj.status;

      for (const k of RESPONSE_KEYS) {
        if (obj[k] != null && obj[k] !== '') {
          return unwrap(obj[k]);
        }
      }

      // If nothing matched but there's exactly one remaining key, use it
      const keys = Object.keys(obj);
      if (keys.length === 1) return unwrap(obj[keys[0]]);

      return JSON.stringify(obj, null, 2);
    }

    return String(value);
  }

  function cleanBoxes() {
    const selectors = [
      '.output-box', '.result-box', '.response-box', '.report-box',
      '[class*="output"]', '[class*="result"]', '[class*="response"]'
    ];
    selectors.forEach(sel => {
      document.querySelectorAll(sel).forEach(box => {
        if (box.dataset.wsUnwrapped) return;
        const txt = (box.innerText || '').trim();
        if (!txt) return;
        if (!txt.startsWith('{')) return;

        try {
          const parsed = JSON.parse(txt);
          const clean = unwrap(parsed);
          if (typeof clean === 'string' && clean !== txt) {
            box.innerText = clean;
            box.dataset.wsUnwrapped = '1';
            console.log('[WS-UNWRAP] Cleaned JSON → text');
          }
        } catch (e) { /* not JSON */ }
      });
    });
  }

  // Hook fetch to unwrap automatically
  const _fetch = window.fetch;
  window.fetch = async function(...args) {
    const res = await _fetch.apply(this, args);
    const url = String(args[0] || '');
    if (url.includes('/api/')) {
      try {
        const clone = res.clone();
        const data = await clone.json();
        if (data && typeof data === 'object' && !data.image && !Array.isArray(data)) {
          // In case caller reads it as JSON, leave as-is; we handle display
        }
      } catch(e) { /* not json */ }
    }
    return res;
  };

  const obs = new MutationObserver(() => setTimeout(cleanBoxes, 300));
  function boot() {
    obs.observe(document.body, { childList: true, subtree: true });
    setTimeout(cleanBoxes, 800);
    setInterval(cleanBoxes, 2000); // periodic sweep
    console.log('[WS] JSON unwrapper active');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
'''

# Write the file
Path("ui/json_unwrapper.js").write_text(unwrapJS, encoding="utf-8")
print("✅ Wrote: ui/json_unwrapper.js")

# Inject into index.html
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
if "json_unwrapper.js" not in html:
    html = html.replace("</body>", '<script src="/ui/json_unwrapper.js"></script>\n</body>', 1)
    p.write_text(html, encoding="utf-8")
    print("✅ Injected json_unwrapper.js")
else:
    print("SKIP: already injected")
