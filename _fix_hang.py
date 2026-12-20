import re
import os

# --- Fix main.py ---
if os.path.exists("main.py"):
    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()

    if "OMP_NUM_THREADS" not in code:
        code = 'import os\nos.environ.setdefault("OMP_NUM_THREADS", "2")\nos.environ.setdefault("ONNX_NUM_THREADS", "2")\nos.environ.setdefault("OPENBLAS_NUM_THREADS", "2")\n\n' + code
    
    if "from fastapi.concurrency import run_in_threadpool" not in code:
        code = 'import asyncio\nfrom fastapi import HTTPException\nfrom fastapi.concurrency import run_in_threadpool\n' + code

    if '@app.get("/health")' not in code:
        health = '\n@app.get("/health")\ndef health_check():\n    return {"status": "ok"}\n'
        code = re.sub(r'(app\s*=\s*FastAPI\([^)]*\))', r'\1' + health, code, count=1)

    pattern = r'@app\.(get|post)\("/api/tools/scan"\).*?(?=@app\.|$)'
    replacement = '''@app.get("/api/tools/scan")
async def scan_tools():
    try:
        result = await asyncio.wait_for(
            run_in_threadpool(_blocking_scan_tools),
            timeout=30.0
        )
        return {"status": "ok", "tools": result}
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Tool registry scan timed out after 30s.")

def _blocking_scan_tools():
    # TODO: Migrate your original scan logic here
    return []

'''
    if '@app.get("/api/tools/scan")' in code:
        code = re.sub(pattern, replacement, code, flags=re.DOTALL)
        print("[OK] Patched /api/tools/scan in main.py")
    else:
        print("[WARN] /api/tools/scan route not found in main.py.")
    
    with open("main.py", "w", encoding="utf-8") as f:
        f.write(code)
else:
    print("[ERR] main.py not found")

# --- Fix index.html ---
if os.path.exists("index.html"):
    with open("index.html", "r", encoding="utf-8") as f:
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
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("[OK] Patched index.html with timeout UI")
else:
    print("[ERR] index.html not found")
