import re
from pathlib import Path

# ---- Setup & Guard ----
p = Path("ui/index.html")
original = p.read_text(encoding="utf-8")
html = original

panel_count_before = html.count('<div id="panel-')
print(f"Panels before: {panel_count_before}")

if panel_count_before < 15:
    print("🛑 ABORT: index.html is damaged. Restore from git first.")
    raise SystemExit(1)

# Save backup
Path("ui/backups/index_before_bigfix.html").write_text(original, encoding="utf-8")

# =====================================================
# 1. Re-inject all custom <script> tags
# =====================================================
SCRIPT_TAGS = [
    '<script src="/ui/json_unwrapper.js"></script>',
    '<script src="/ui/tool_catalog_loader.js"></script>',
    '<script src="/ui/tool_registry.js"></script>',
    '<script src="/ui/action_toolbar.js"></script>',
    '<script src="/ui/image_renderer.js"></script>',
    '<script src="/ui/scroll_repair.js"></script>',
    '<script src="/ui/chat_attach_menu.js"></script>',
]

# Remove any existing instances first (idempotent)
for tag in SCRIPT_TAGS:
    html = html.replace(tag + "\n", "")
    html = html.replace(tag, "")

# Inject all before </body>
script_block = "\n".join(SCRIPT_TAGS)
if "</body>" in html:
    html = html.replace("</body>", script_block + "\n</body>", 1)
    print(f"✅ Injected {len(SCRIPT_TAGS)} script tags")
else:
    print("⚠️ No </body> tag found")

# =====================================================
# 2. Re-add the 21st Tool Registry panel (surgical)
# =====================================================
if 'id="panel-registry"' not in html:
    # Add sidebar nav item after panel-tools
    nav_old = '<li class="nav-item" data-target="panel-tools">🛠️ 13. Tool Hub</li>'
    nav_new = nav_old + '\n                <li class="nav-item" data-target="panel-registry">🔧 21. Tool Registry</li>'
    if nav_old in html:
        html = html.replace(nav_old, nav_new, 1)
        print("✅ Added sidebar item: 🔧 21. Tool Registry")
    else:
        print("⚠️ Could not find panel-tools nav item")

    # Add panel content after panel-tools div
    # Find end of panel-tools block
    panel_start = html.find('id="panel-tools"')
    if panel_start > 0:
        panel_start = html.rfind('<', 0, panel_start)
        depth = 0
        i = panel_start
        panel_end = None
        while i < len(html):
            if html[i:i+4] == '<div':
                depth += 1
            elif html[i:i+6] == '</div>':
                depth -= 1
                if depth == 0:
                    panel_end = i + 6
                    break
            i += 1

        if panel_end:
            new_panel = '''

            <!-- 21. Tool Registry -->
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
            </div>'''
            html = html[:panel_end] + new_panel + html[panel_end:]
            print("✅ Added Tool Registry panel")

# =====================================================
# 3. Add chat "+" attachment menu button
# =====================================================
# Find the chat input footer in panel-chat
chat_input_marker = 'id="chatInput"'
if 'id="ws-attach-btn"' not in html and chat_input_marker in html:
    # The input footer typically looks like: <div class="input-footer"><input ...><button ...>Execute</button></div>
    # Find the <input id="chatInput" ...> and insert a "+" button before it
    idx = html.find(chat_input_marker)
    if idx > 0:
        # Find the enclosing <input tag start
        input_start = html.rfind('<input', 0, idx)
        if input_start > 0:
            plus_button = '''<button id="ws-attach-btn" title="Attach / Actions" onclick="wsToggleAttachMenu(event)"
                style="background:#1e40af;color:white;border:0;border-radius:6px;padding:9px 14px;cursor:pointer;font-size:16px;margin-right:6px;">+</button>
                <div id="ws-attach-menu" style="display:none;position:absolute;bottom:70px;left:20px;background:#0f172a;border:1px solid #334155;border-radius:10px;padding:8px;z-index:10000;box-shadow:0 20px 40px rgba(0,0,0,0.6);min-width:280px;">
                    <div class="ws-am-item" onclick="wsAttachAction('file')">📎 Attach files / photos</div>
                    <div class="ws-am-item" onclick="wsAttachAction('screenshot')">📷 Take a screenshot</div>
                    <div class="ws-am-item" onclick="wsAttachAction('image')">🖼️ Create image</div>
                    <div class="ws-am-item" onclick="wsAttachAction('websearch')">🌐 Web search</div>
                    <div class="ws-am-item" onclick="wsAttachAction('research')">🔬 Deep research</div>
                    <div class="ws-am-item" onclick="wsAttachAction('memory')">📚 Feed knowledge</div>
                    <div class="ws-am-item" onclick="wsAttachAction('code')">💻 Code task</div>
                    <div class="ws-am-item" onclick="wsAttachAction('clear')">🗑️ Clear chat</div>
                </div>
                '''
            html = html[:input_start] + plus_button + html[input_start:]
            print("✅ Added chat '+ ' attachment button")

# =====================================================
# 4. Add image editor controls to Image Studio panel
# =====================================================
if 'id="ws-image-editor"' not in html:
    image_panel_marker = 'id="panel-image"'
    idx = html.find(image_panel_marker)
    if idx > 0:
        # Find the </div> that closes content-area
        # Look for the panel-header after panel-image start
        search_from = idx
        content_area_end = html.find('</div>\n            </div>', search_from)
        if content_area_end == -1:
            # Alternative: insert right before the panel closes
            # Find panel-image open tag, then find matching close
            panel_open = html.rfind('<', 0, idx)
            depth = 0
            i = panel_open
            panel_close = None
            while i < len(html):
                if html[i:i+4] == '<div':
                    depth += 1
                elif html[i:i+6] == '</div>':
                    depth -= 1
                    if depth == 0:
                        panel_close = i
                        break
                i += 1
            if panel_close:
                editor_html = '''
                    <div class="card" id="ws-image-editor">
                        <div class="card-title">✏️ Image Editor (Crop · Resize · Rotate · Filters)</div>
                        <div style="margin-top:12px;">
                            <input type="file" id="ws-img-editor-file" accept="image/*"
                                   style="margin-bottom:10px;color:#cbd5e1;font-size:13px;">
                            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
                                <label style="color:#94a3b8;font-size:12px;">Width: <input type="number" id="ws-img-w" value="512" style="width:80px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
                                <label style="color:#94a3b8;font-size:12px;">Height: <input type="number" id="ws-img-h" value="512" style="width:80px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
                                <label style="color:#94a3b8;font-size:12px;">Rotate: <select id="ws-img-rotate" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label>
                                <label style="color:#94a3b8;font-size:12px;">Filter: <select id="ws-img-filter" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option value="none">None</option><option value="grayscale">Grayscale</option><option value="sepia">Sepia</option><option value="blur">Blur</option><option value="sharpen">Sharpen</option><option value="invert">Invert</option></select></label>
                                <label style="color:#94a3b8;font-size:12px;">Brightness: <input type="range" id="ws-img-bright" min="50" max="150" value="100" style="vertical-align:middle;"></label>
                                <label style="color:#94a3b8;font-size:12px;">Contrast: <input type="range" id="ws-img-contrast" min="50" max="150" value="100" style="vertical-align:middle;"></label>
                            </div>
                            <button class="btn-action" onclick="wsApplyImageEdit()">✏️ Apply Edit</button>
                            <div id="ws-image-editor-out" style="margin-top:12px;"></div>
                        </div>
                    </div>
                '''
                html = html[:panel_close] + editor_html + html[panel_close:]
                print("✅ Added Image Editor card")

# =====================================================
# 5. Add video editor controls to Video Studio panel
# =====================================================
if 'id="ws-video-editor"' not in html:
    video_panel_marker = 'id="panel-video"'
    idx = html.find(video_panel_marker)
    if idx > 0:
        panel_open = html.rfind('<', 0, idx)
        depth = 0
        i = panel_open
        panel_close = None
        while i < len(html):
            if html[i:i+4] == '<div':
                depth += 1
            elif html[i:i+6] == '</div>':
                depth -= 1
                if depth == 0:
                    panel_close = i
                    break
            i += 1
        if panel_close:
            video_html = '''
                    <div class="card" id="ws-video-editor">
                        <div class="card-title">🎬 Video Editor (Timeline · Subtitles · Trim)</div>
                        <div style="margin-top:12px;">
                            <input type="file" id="ws-video-editor-file" accept="video/*"
                                   style="margin-bottom:10px;color:#cbd5e1;font-size:13px;">
                            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
                                <label style="color:#94a3b8;font-size:12px;">Trim Start (s): <input type="number" id="ws-vid-start" value="0" style="width:70px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
                                <label style="color:#94a3b8;font-size:12px;">Trim End (s): <input type="number" id="ws-vid-end" value="10" style="width:70px;padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"></label>
                                <label style="color:#94a3b8;font-size:12px;">Resolution: <select id="ws-vid-res" style="padding:4px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;"><option>1920x1080</option><option>1280x720</option><option>854x480</option></select></label>
                            </div>
                            <textarea id="ws-vid-subs" placeholder="Subtitles (SRT format)" style="width:100%;min-height:80px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:8px;font-family:monospace;font-size:12px;box-sizing:border-box;"></textarea>
                            <div style="margin-top:10px;">
                                <button class="btn-action" onclick="wsApplyVideoEdit()">🎬 Apply Edit</button>
                            </div>
                            <div id="ws-video-editor-out" style="margin-top:12px;color:#94a3b8;font-size:12px;">
                                <em>Note: video editing requires FFmpeg. Install FFmpeg for full features.</em>
                            </div>
                        </div>
                    </div>
                '''
                html = html[:panel_close] + video_html + html[panel_close:]
                print("✅ Added Video Editor card")

# =====================================================
# 6. Final validation
# =====================================================
panel_count_after = html.count('<div id="panel-')
print(f"\nPanels after: {panel_count_after}")

if panel_count_after < panel_count_before:
    print("🛑 ABORT: panel count decreased. Not writing.")
    raise SystemExit(1)

# Write
p.write_text(html, encoding="utf-8")
print(f"✅ Wrote ui/index.html ({len(html)} bytes)")
print(f"   Size before: {len(original)}, after: {len(html)}")
