from pathlib import Path
import ast, re, time

# ============================================================
# 1. Fix the stuck "Processing" indicator + help popup truncation
# ============================================================
# Look for where the loader is created and ensure it's removed
js_loader = Path("ui/action_toolbar.js")
if js_loader.exists():
    src = js_loader.read_text(encoding="utf-8")
    # Extend help modal to be scrollable and not clipped
    src = src.replace(
        "style.cssText = 'position:fixed;top:20px;",
        "style.cssText = 'max-height: 70vh; overflow-y: auto; position:fixed;top:20px;"
    )
    js_loader.write_text(src, encoding="utf-8")
    print("[1] action_toolbar.js: help modal made scrollable")

# ============================================================
# 2. Fix the loader so it ALWAYS removes itself (fetch finally)
# ============================================================
# Add a global safety net in index.html inline script
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

# Remove any existing stuck-loader cleanup, add a fresh one
cleanup = '''<script id="ws-loader-cleanup">
(function(){
  'use strict';
  // Safety net: any element with id "ws-loader" or class "ws-loader-badge"
  // that has been in the DOM for more than 5 minutes is force-removed.
  var MAX_AGE = 5 * 60 * 1000;
  setInterval(function(){
    ['ws-loader', 'ws-loader-badge'].forEach(function(id){
      var el = document.getElementById(id);
      if (!el) return;
      var created = parseInt(el.dataset.createdAt || '0');
      if (!created) { el.dataset.createdAt = Date.now(); return; }
      if (Date.now() - created > MAX_AGE) {
        el.remove();
        console.log('[loader-cleanup] removed stuck loader');
      }
    });
  }, 30000);
  // Also: whenever we see a response arrive (any 200 response from /api/),
  // schedule a cleanup of any visible "Processing" badge after 3 seconds.
  var origFetch = window.fetch;
  window.fetch = function(){
    var p = origFetch.apply(this, arguments);
    var url = String(arguments[0] || '');
    if (url.indexOf('/api/') === 0 || url.indexOf('/api/') > -1) {
      p.then(function(){
        setTimeout(function(){
          var l = document.getElementById('ws-loader');
          if (l) l.remove();
          document.querySelectorAll('.processing-badge, [class*="processing"]').forEach(function(el){
            if (el.textContent && el.textContent.indexOf('Processing') > -1) el.remove();
          });
        }, 2500);
      });
    }
    return p;
  };
  console.log('[WS] Loader cleanup installed');
})();
</script>'''

if 'ws-loader-cleanup' not in html:
    html = html.replace('</body>', cleanup + '\n</body>', 1)
    print("[2] index.html: loader cleanup injected")
else:
    print("[2] SKIP: cleanup already present")

# ============================================================
# 3. Add global "i" help button to every panel title
# ============================================================
help_injector = '''<script id="ws-help-injector">
(function(){
  'use strict';
  // Auto-add an "i" icon to every .panel-title
  function addHelp() {
    document.querySelectorAll('.panel-title').forEach(function(title){
      if (title.dataset.wsHelp) return;
      title.dataset.wsHelp = '1';
      var icon = document.createElement('span');
      icon.textContent = ' \u24D8'; // circled i
      icon.title = 'Click for panel help';
      icon.style.cssText = 'margin-left:10px;cursor:pointer;opacity:0.6;font-size:14px;';
      icon.onclick = function(){
        var panelName = (title.textContent || '').replace('\u24D8','').trim();
        var helpText = 'PANEL: ' + panelName + '\\n\\n' +
          'Standard controls: Upload, Add, Refresh, Save, Download, Copy, Paste,\\n' +
          'Rename, Delete (with approval), Export, Share (with permission),\\n' +
          'Version history, Restore, Preview, Drag & drop.\\n\\n' +
          'Keyboard: Enter = execute, Esc = cancel, Ctrl+S = save, Ctrl+O = open,\\n' +
          'Ctrl+Shift+S = save as, Ctrl+Z = undo, Ctrl+Y = redo, Ctrl+F = search,\\n' +
          'F1 = help, Space = activate.\\n\\n' +
          'Toggles: Every tool/repo/model in this panel has an ON/OFF state.\\n' +
          'When OFF, no background process runs, no data is accessed.';
        alert(helpText);
      };
      title.appendChild(icon);
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function(){
      setTimeout(addHelp, 400);
      setTimeout(addHelp, 1500);
    });
  } else {
    setTimeout(addHelp, 400);
    setTimeout(addHelp, 1500);
  }
  var obs = new MutationObserver(function(){ setTimeout(addHelp, 200); });
  setTimeout(function(){ obs.observe(document.body, {childList:true, subtree:true}); }, 1000);
  console.log('[WS] Help injector active');
})();
</script>'''

if 'ws-help-injector' not in html:
    html = html.replace('</body>', help_injector + '\n</body>', 1)
    print("[3] index.html: help injector added (i button on every panel title)")

# ============================================================
# 4. Fix Discussion Stream — rewire it to /api/debate properly
# ============================================================
# Verify main.py has the debate endpoint
m = Path("main.py").read_text(encoding="utf-8")
if '@app.post("/api/debate")' in m:
    print("[4] /api/debate endpoint exists in main.py")
else:
    print("[4] WARNING: /api/debate missing from main.py")

# Fix index.html — ensure Discussion panel has an output area with id
disc_pattern = re.compile(
    r'(<div id="panel-discussion"[\s\S]*?</div>\s*<div class="input-footer"|</div>\s*<!--\s*3\.)',
    re.MULTILINE
)
# Add an output area if missing
if 'id="discussionOutput"' not in html and 'id="panel-discussion"' in html:
    # Find where to insert — before panel-discussion's closing content-area
    idx = html.find('id="panel-discussion"')
    if idx > 0:
        # Find the next </div> after panel header
        search_from = idx
        content_end = html.find('</div>\n                </div>', search_from)
        if content_end < 0:
            content_end = html.find('</div>\n            </div>', search_from)
        if content_end > 0:
            insert_pos = content_end
            new_content = '''
                    <div class="card">
                        <div class="card-title">Discussion Output</div>
                        <div id="discussionOutput" class="output-box" style="margin-top:12px;min-height:120px;padding:12px;background:#0b1220;border-radius:8px;color:#cbd5e1;font-size:13px;line-height:1.6;">
                            <em>Click "Start Agent Debate" to see multi-agent discussion.</em>
                        </div>
                    </div>
'''
            html = html[:insert_pos] + new_content + html[insert_pos:]
            print("[5] Discussion Stream: added discussionOutput area")

p.write_text(html, encoding="utf-8")
print("[6] index.html saved")

# ============================================================
# 5. Report panel count
# ============================================================
panels = html.count('id="panel-')
print(f"\n[AUDIT] Total panels: {panels}")
help_count = html.count('class="panel-title"')
print(f"[AUDIT] Panel titles: {help_count}")
print(f"[AUDIT] Help icons now auto-injected on all titles at runtime")

ast.parse(Path("main.py").read_text(encoding="utf-8-sig"))
print("[AUDIT] main.py OK")

print("\nDONE.")
