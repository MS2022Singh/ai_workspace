import re
from pathlib import Path

p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

if "panel-registry" in html:
    print("SKIP: panel-registry already exists")
    raise SystemExit(0)

# --- 1. Insert sidebar item after panel-tools nav ---
nav_old = '<li class="nav-item" data-target="panel-tools">🛠️ 13. Tool Hub</li>'
nav_new = nav_old + '\n                <li class="nav-item" data-target="panel-registry">🔧 21. Tool Registry</li>'
if nav_old in html:
    html = html.replace(nav_old, nav_new, 1)
    print("[1/3] Added sidebar item for panel-registry")
else:
    print("[1/3] ERROR: sidebar nav pattern not found")
    raise SystemExit(1)

# --- 2. Insert panel after #panel-tools block ---
# Find #panel-tools opening and locate matching close
start = html.find('id="panel-tools"')
if start == -1:
    print("[2/3] ERROR: panel-tools not found")
    raise SystemExit(1)
start = html.rfind('<', 0, start)

# Count depth to find matching </div>
depth = 0
i = start
end = None
while i < len(html):
    if html[i:i+4] == '<div':
        depth += 1
    elif html[i:i+6] == '</div>':
        depth -= 1
        if depth == 0:
            end = i + 6
            break
    i += 1

if end is None:
    print("[2/3] ERROR: could not find matching </div>")
    raise SystemExit(1)

new_panel = '''

            <!-- 21. Tool Registry (Add/Remove Repos) -->
            <div id="panel-registry" class="view-panel">
                <div class="panel-header"><div class="panel-title">🔧 Tool Registry — Add / Remove Repositories</div></div>
                <div class="content-area">
                    <div class="card">
                        <div class="card-title">➕ Add Repository / Tool</div>
                        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
                            <input type="text" id="registry-url-input" placeholder="https://github.com/user/repo"
                                   style="flex:1;min-width:280px;padding:9px 12px;border-radius:6px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;font-size:13px;">
                            <button class="btn-action" onclick="registryAddTool()" style="padding:9px 18px;">➕ Add</button>
                            <button class="btn-action" onclick="registryLoadTools()" style="padding:9px 18px;background:#334155;">🔄 Refresh</button>
                        </div>
                        <div id="registry-status" style="margin-top:10px;color:#94a3b8;font-size:13px;"></div>
                    </div>

                    <div class="card">
                        <div class="card-title">📦 Registered Tools</div>
                        <input type="text" id="registry-filter" placeholder="🔍 Filter tools..."
                               oninput="registryFilter()"
                               style="width:100%;box-sizing:border-box;padding:8px 12px;margin-top:10px;border-radius:6px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;font-size:13px;">
                        <div id="registry-list" style="margin-top:12px;color:#cbd5e1;font-size:13px;">
                            <em>Loading…</em>
                        </div>
                    </div>
                </div>
            </div>
'''

html = html[:end] + new_panel + html[end:]
print("[2/3] Inserted panel-registry after panel-tools")

# --- 3. Add script tag ---
if "/ui/tool_registry.js" not in html:
    html = html.replace("</body>", '<script src="/ui/tool_registry.js"></script>\n</body>', 1)
    print("[3/3] Injected tool_registry.js script tag")
else:
    print("[3/3] SKIP: script already present")

# Verify structure
p.write_text(html, encoding="utf-8")
print("DONE: index.html updated")
