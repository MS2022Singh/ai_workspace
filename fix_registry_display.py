from pathlib import Path
p = Path("ui/tool_registry.js")
src = p.read_text(encoding="utf-8")

# Add status badges + error display
old_map = src[
    src.find('list.innerHTML = d.tools.map'):
    src.find('}).join(\'\');') + len('}).join(\'\');')
]

new_map = '''list.innerHTML = d.tools.map(t => {
        const safeName = String(t.name || '').replace(/[<>"]/g, '');
        const status = String(t.status || 'registered');
        const isCloned = status === 'cloned';
        const badgeColor = isCloned ? '#10b981' : '#f59e0b';
        const badgeText = isCloned ? '✓ cloned' : '⚠ registered (clone failed)';
        const err = t.clone_error ? '<div style="font-size:11px;color:#ef4444;margin-top:4px;">Error: ' + t.clone_error.substring(0,80) + '</div>' : '';
        return '<div class="toggle-row" data-name="' + safeName + '" ' +
               'style="display:flex;justify-content:space-between;align-items:center;padding:10px 4px;border-bottom:1px solid #1e293b;">' +
               '<div><div><b>' + safeName + '</b> <span style="color:' + badgeColor + ';font-size:11px;">' + badgeText + '</span></div>' + err + '</div>' +
               '<button class="btn-action" style="background:#7f1d1d;color:#fecaca;padding:5px 14px;font-size:12px;" ' +
               'onclick="registryRemoveTool(\\'' + safeName.replace(/'/g, "\\\\'") + '\\')">Remove</button>' +
               '</div>';
      }).join('');'''

src = src.replace(old_map, new_map)
p.write_text(src, encoding="utf-8")
print("Updated: tool_registry.js — status badges + error display")
