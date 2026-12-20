(function() {
  'use strict';

  function extractFromJson(raw) {
    if (!raw) return null;
    var s = String(raw);
    if (s.indexOf('"response"') === -1 && s.indexOf('"result"') === -1) return null;
    var keys = ['response','result','report','code','output','storyboard','debate','text','message'];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      // Match "key":"..." allowing escaped quotes
      var re = new RegExp('"' + k + '"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"');
      var m = s.match(re);
      if (m && m[1] && m[1].length > 5) {
        try { return JSON.parse('"' + m[1] + '"'); }
        catch(e) { return m[1].replace(/\\n/g, '\n').replace(/\\"/g, '"'); }
      }
    }
    return null;
  }

  function unwrapAll() {
    // Grab every element that might hold text
    var candidates = document.querySelectorAll(
      'pre, code, div, span, p, td'
    );
    var count = 0;
    candidates.forEach(function(el) {
      if (el.dataset.wsUnwrapped) return;
      var txt = el.textContent || '';
      // Only look at elements whose text STARTS with {"response" or similar
      var trimmed = txt.trim();
      if (trimmed.length < 40) return;
      if (trimmed.indexOf('{"') === 0 && trimmed.indexOf('"response"') > 0) {
        var clean = extractFromJson(trimmed);
        if (clean) {
          el.textContent = clean;
          el.dataset.wsUnwrapped = '1';
          count++;
        }
      } else if (txt.indexOf('{"response"') > 0 && txt.indexOf('{"response"') < txt.length - 100) {
        // Embedded JSON within longer text - preserve the prefix
        var idx = txt.indexOf('{"response"');
        var prefix = txt.substring(0, idx).trim();
        var clean2 = extractFromJson(txt.substring(idx));
        if (clean2) {
          el.textContent = (prefix ? prefix + '\n\n' : '') + clean2;
          el.dataset.wsUnwrapped = '1';
          count++;
        }
      }
    });
    if (count > 0) console.log('[unwrap] cleaned ' + count + ' element(s)');
  }

  // Debounced - only run after DOM changes, never in a loop
  var pending = null;
  function schedule() {
    if (pending) return;
    pending = setTimeout(function() {
      pending = null;
      try { unwrapAll(); } catch(e) { console.warn('[unwrap]', e); }
    }, 400);
  }

  var origFetch = window.fetch;
  window.fetch = function() {
    var p = origFetch.apply(this, arguments);
    p.then(function() { setTimeout(schedule, 100); setTimeout(schedule, 800); });
    return p;
  };

  function boot() {
    setTimeout(schedule, 300);
    setTimeout(schedule, 1200);
    console.log('[WS] JSON unwrapper v4 active');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
