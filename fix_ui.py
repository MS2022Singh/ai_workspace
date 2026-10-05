from pathlib import Path

p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")

before = html.count('<div id="panel-')
print("Panels before: " + str(before))

if before < 15:
    print("ABORT: file too small, restore from git first")
    raise SystemExit(1)

Path("ui/backups").mkdir(parents=True, exist_ok=True)
Path("ui/backups/index_pre_fix.html").write_text(html, encoding="utf-8")

# --- Remove ALL custom script tags (idempotent cleanup) ---
names = ["json_unwrapper","tool_catalog_loader","tool_registry","action_toolbar",
         "image_renderer","scroll_repair","chat_attach_menu","editors","ui_enhancer","tool_add_bar"]
for n in names:
    for pat in ['<script src="/ui/' + n + '.js"></script>',
                '<script src="/' + n + '.js"></script>',
                '<script src="' + n + '.js"></script>']:
        html = html.replace(pat + "\n", "")
        html = html.replace(pat, "")

# --- Add all script tags before </body> ---
tags = "\n".join(['<script src="/ui/' + n + '.js"></script>' for n in
                  ["json_unwrapper","tool_catalog_loader","tool_registry",
                   "action_toolbar","image_renderer","scroll_repair",
                   "chat_attach_menu","editors","ui_enhancer"]])
html = html.replace("</body>", tags + "\n</body>", 1)
print("Added 9 script tags")

# --- Add Tool Registry nav item ---
if 'data-target="panel-registry"' not in html:
    marker = '<li class="nav-item" data-target="panel-help">'
    if marker in html:
        idx = html.find(marker)
        line_start = html.rfind("\n", 0, idx) + 1
        indent = html[line_start:idx]
        end = html.find("</li>", idx) + 5
        new_nav = "\n" + indent + '<li class="nav-item" data-target="panel-registry">\U0001F527 21. Tool Registry</li>'
        html = html[:end] + new_nav + html[end:]
        print("Added Tool Registry nav item")

# --- Add Tool Registry panel before </main> ---
if 'id="panel-registry"' not in html:
    REGISTRY_PANEL = "\n".join([
        '',
        '            <!-- 21. Tool Registry -->',
        '            <div id="panel-registry" class="view-panel">',
        '                <div class="panel-header"><div class="panel-title">\U0001F527 Tool Registry</div></div>',
        '                <div class="content-area">',
        '                    <div class="card">',
        '                        <div class="card-title">\u2795 Add Repository / Tool</div>',
        '                        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">',
        '                            <input type="text" id="registry-url-input" placeholder="https://github.com/user/repo" style="flex:1;min-width:280px;padding:9px 12px;border-radius:6px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;font-size:13px;">',
        '                            <button class="btn-action" onclick="registryAddTool()" style="padding:9px 18px;">\u2795 Add</button>',
        '                            <button class="btn-action" onclick="registryLoadTools()" style="padding:9px 18px;background:#334155;">\U0001F504 Refresh</button>',
        '                        </div>',
        '                        <div id="registry-status" style="margin-top:10px;color:#94a3b8;font-size:13px;"></div>',
        '                    </div>',
        '                    <div class="card">',
        '                        <div class="card-title">\U0001F4E6 Registered Tools</div>',
        '                        <input type="text" id="registry-filter" placeholder="\U0001F50D Filter tools..." oninput="registryFilter()" style="width:100%;box-sizing:border-box;padding:8px 12px;margin-top:10px;border-radius:6px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;font-size:13px;">',
        '                        <div id="registry-list" style="margin-top:12px;color:#cbd5e1;font-size:13px;"><em>Loading\u2026</em></div>',
        '                    </div>',
        '                </div>',
        '            </div>',
        '',
    ])
    html = html.replace("</main>", REGISTRY_PANEL + "        </main>", 1)
    print("Added Tool Registry panel")

after = html.count('<div id="panel-')
print("Panels after: " + str(after))

if after < before:
    print("ABORT: panel count decreased")
    raise SystemExit(1)

p.write_text(html, encoding="utf-8")
print("SAVED - Size: " + str(len(html)) + " bytes")
