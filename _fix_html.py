import os
import glob

# Search for index.html recursively
html_files = glob.glob("**/index.html", recursive=True)

if not html_files:
    print("[ERR] Could not find index.html anywhere in the project.")
else:
    for html_path in html_files:
        with open(html_path, "r", encoding="utf-8") as f:
            html = f.read()
        
        js_patch = """
<script>
// Patch for Tool Registry Hang
const originalLoadToolRegistry = window.loadToolRegistry;
window.loadToolRegistry = async function() {
  const panel = document.getElementById("tool-registry-panel") || document.body;
  panel.innerHTML = `<span class="status-loading">Scanning tool registry…</span>`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 35000);

  try {
    const res = await fetch("/api/tools/scan", { signal: controller.signal });
    clearTimeout(timeoutId);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    
    if(data.tools && data.tools.length > 0) {
        panel.innerHTML = data.tools.map(t => `<div>${t.name || t}</div>`).join('');
    } else {
        panel.innerHTML = `<span>No tools found or scan returned empty.</span>`;
    }
  } catch (err) {
    clearTimeout(timeoutId);
    panel.innerHTML = `
      <span class="status-error">Registry scan failed/timed out: ${err.message}</span>
      <button onclick="loadToolRegistry()" style="margin-left:10px;">Retry</button>`;
  }
};
</script>
"""
        if "AbortController" not in html:
            html = html.replace("</body>", js_patch + "\n</body>")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"[OK] Patched {html_path} with timeout UI")
        else:
            print(f"[SKIP] {html_path} already patched")
