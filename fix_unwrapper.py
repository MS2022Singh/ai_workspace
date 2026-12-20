from pathlib import Path

Path("ui/json_unwrapper.js").write_text('''(function() {
  'use strict';

  function render(text) {
    // Trim and remove leading {"response":" wrapper patterns
    let t = String(text || '');
    // If it starts with {"response":"...", extract the response value
    const m = t.match(/^\\s*\\{\\s*"response"\\s*:\\s*"([\\s\\S]*?)"\\s*,\\s*"result"/);
    if (m) {
      try {
        return JSON.parse('"' + m[1] + '"');
      } catch (e) { return m[1].replace(/\\\\n/g, '\\n').replace(/\\\\"/g, '"'); }
    }
    // If it's a full JSON object, unwrap it
    if (t.startsWith('{') && t.endsWith('}')) {
      try {
        const obj = JSON.parse(t);
        for (const k of ['response','result','report','output','storyboard','content','text','answer']) {
          if (obj[k]) return obj[k];
        }
      } catch (e) { /* not clean JSON */ }
    }
    // Unescape literal \\n that came through as text
    return t.replace(/\\\\n/g, '\\n').replace(/\\\\t/g, '\\t');
  }

  function cleanAll() {
    document.querySelectorAll('[class*="result"], [class*="output"], [class*="response"], pre, code').forEach(box => {
      if (box.dataset.wsUnwrapped) return;
      const txt = box.innerText || '';
      if (!txt) return;
      // Detect raw JSON or escaped strings
      const looksRaw = txt.trim().startsWith('{"') || (txt.includes('\\\\n') && txt.includes('\\\\"')) || txt.includes('\\"response\\"');
      if (!looksRaw) return;
      const cleaned = render(txt);
      if (cleaned && cleaned !== txt) {
        box.innerText = cleaned;
        box.dataset.wsUnwrapped = '1';
      }
    });
  }

  // Debounce to avoid loop
  let timeout = null;
  function schedule() {
    clearTimeout(timeout);
    timeout = setTimeout(cleanAll, 400);
  }

  function boot() {
    // Hook fetch responses
    const origFetch = window.fetch;
    window.fetch = async function(...args) {
      const res = await origFetch.apply(this, args);
      const url = String(args[0] || '');
      if (url.includes('/api/')) {
        setTimeout(cleanAll, 200);
        setTimeout(cleanAll, 800);
      }
      return res;
    };
    // One-shot scan on load, not observer-driven
    setTimeout(cleanAll, 500);
    setTimeout(cleanAll, 1500);
    console.log('[JSON Unwrapper] Loaded (debounced)');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
''', encoding="utf-8")
print("✅ json_unwrapper.js: rewritten with escaped-JSON handling + debounce")
