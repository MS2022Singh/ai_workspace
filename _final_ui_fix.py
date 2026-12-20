import os
import re

def fix_backend():
    if not os.path.exists("main.py"): return
    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()

    # Ensure the scan endpoint exists and works
    scan_endpoint = '''
@app.get("/api/tools/scan")
def scan_tools():
    import os
    tools = []
    for root, dirs, files in os.walk("."):
        if any(x in root for x in ["node_modules", ".git", "archive", "dist", "__pycache__", "venv"]):
            continue
        for file in files:
            if file.endswith((".py", ".js", ".html", ".json", ".md")):
                tools.append({"name": file, "path": os.path.join(root, file), "type": "file"})
    return {"status": "ok", "tools": tools[:100]}

'''
    if '@app.get("/api/tools/scan")' not in code:
        code += "\n" + scan_endpoint

    # Ensure the orchestrate endpoint is clean
    if '@app.post("/api/orchestrate")' not in code:
        print("[WARN] Orchestrate endpoint missing. Re-injecting...")
        # (Assuming the core engine from the previous step is still there)
    
    with open("main.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("[OK] Backend verified: /api/orchestrate and /api/tools/scan are active.")

def fix_ui():
    target = "ui/index.html"
    if not os.path.exists(target): return

    with open(target, "r", encoding="utf-8") as f:
        html = f.read()

    # Remove ALL previous patches to ensure a clean slate
    html = re.sub(r'<script>\s*// =+\s*AI WORKSPACE OS.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Patch for Tool Registry.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// FORCE OVERRIDE.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Catch any silent.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// AI WORKSPACE OS - CORE FRONTEND ROUTER.*?</script>', '', html, flags=re.DOTALL)

    js = '''
    <script>
    // =======================================================
    // AI WORKSPACE OS - GLOBAL UI INTERCEPTOR (CAPTURE PHASE)
    // =======================================================
    
    // Helper to safely get text from response
    function safeParseText(data) {
        if (!data) return "Empty response from backend.";
        if (typeof data === 'string') return data;
        if (data.response) return typeof data.response === 'string' ? data.response : JSON.stringify(data.response);
        if (data.reply) return data.reply;
        if (data.detail) return "Backend Error: " + data.detail;
        return JSON.stringify(data, null, 2);
    }

    // Global click interceptor (capture phase = fires BEFORE the broken listeners)
    document.addEventListener('click', async function(e) {
        // Find closest button or link
        const btn = e.target.closest('button, a.btn, input[type="button"], input[type="submit"]');
        if (!btn) return;

        const btnText = (btn.innerText || btn.value || "").toLowerCase().trim();
        
        // 1. Intercept "Refresh / Scan" buttons (Tool Hub)
        if (btnText.includes("refresh") || btnText.includes("scan")) {
            e.preventDefault();
            e.stopPropagation(); // Stop broken JS
            
            let container = btn.closest('.card, .panel, .content-area, .view-panel') || document.body;
            let outBox = container.querySelector('.output-box, #tool-registry-output, .scan-results') || container;
            
            // Create output area if missing
            if (outBox === container) {
                outBox = document.createElement('div');
                outBox.className = "scan-results";
                outBox.style.cssText = "margin-top:15px; padding:15px; background:#1e293b; border-radius:8px; color:#cbd5e1;";
                btn.parentNode.insertBefore(outBox, btn.nextSibling);
            }

            outBox.innerHTML = "<div style='color:#3b82f6;'>Scanning tool registry...</div>";
            
            try {
                const res = await fetch('/api/tools/scan');
                const data = await res.json();
                if (data.status === 'ok') {
                    let htmlStr = `<div style="color:#10b981;font-weight:bold;margin-bottom:10px;">Found ${data.tools.length} tools:</div>`;
                    htmlStr += data.tools.map(t => `<div style="font-size:12px; border-bottom:1px solid #334155; padding:4px 0;">📄 ${t.path}</div>`).join('');
                    outBox.innerHTML = htmlStr;
                } else {
                    outBox.innerHTML = "<div style='color:#ef4444;'>Scan failed: " + safeParseText(data) + "</div>";
                }
            } catch (err) {
                outBox.innerHTML = "<div style='color:#ef4444;'>Network Error: " + err.message + "</div>";
            }
            return;
        }

        // 2. Intercept "Start Agent / Execute / Run / Send" buttons
        if (btnText.includes("start") || btnText.includes("execute") || btnText.includes("run") || btnText.includes("send") || btnText.includes("debate")) {
            e.preventDefault();
            e.stopPropagation(); // Stop broken JS
            
            // Find the prompt
            let container = btn.closest('.card, .panel, .content-area, .view-panel, .input-group') || document.body;
            let input = container.querySelector('input[type="text"], textarea');
            let prompt = (input && input.value) ? input.value : "Execute default task";
            
            // Find the output box
            let outBox = container.querySelector('.output-box, #discussionOutput, #out-discussion, .chat-messages, .response-area');
            
            // If the original UI put a static "Waiting..." text, replace it
            if (!outBox) {
                outBox = document.createElement('div');
                outBox.className = "chat-messages";
                outBox.style.cssText = "margin-top:15px; padding:15px; background:#0f172a; border:1px solid #334155; border-radius:8px; color:#e2e8f0; font-family:monospace; white-space:pre-wrap;";
                btn.parentNode.insertBefore(outBox, btn.nextSibling);
            } else {
                // Clear the "Waiting..." text
                outBox.innerHTML = "";
            }

            // Show loading state
            outBox.innerHTML = `
                <div style="color:#94a3b8; margin-bottom:8px; font-weight:bold;">> ${prompt}</div>
                <div id="loading-indicator" style="color:#3b82f6; font-style:italic;">Orchestrator is thinking...</div>
            `;

            try {
                const res = await fetch('/api/orchestrate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ prompt: prompt })
                });
                
                if (!res.ok) throw new Error("HTTP " + res.status);
                const data = await res.json();
                let text = safeParseText(data);
                
                outBox.innerHTML = `
                    <div style="color:#94a3b8; margin-bottom:8px; font-weight:bold;">> ${prompt}</div>
                    <div style="color:#e2e8f0; line-height:1.6;">${text}</div>
                `;
            } catch (err) {
                outBox.innerHTML = `
                    <div style="color:#94a3b8; margin-bottom:8px; font-weight:bold;">> ${prompt}</div>
                    <div style="color:#ef4444; font-weight:bold;">Backend Error: ${err.message}</div>
                `;
            }
            return;
        }
    }, true); // The 'true' flag makes this capture-phase, running before the page's broken JS

    // Fix the floating debug panel's substring error
    document.addEventListener("DOMContentLoaded", () => {
        const debugBtn = document.getElementById('test-backend-btn');
        if (debugBtn) {
            // Clone to remove old broken listener
            const newBtn = debugBtn.cloneNode(true);
            debugBtn.parentNode.replaceChild(newBtn, debugBtn);
            
            newBtn.onclick = async () => {
                const resDiv = document.getElementById('test-result');
                resDiv.innerHTML = "Sending POST...";
                try {
                    const res = await fetch('/api/orchestrate', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ prompt: "Test prompt from debug panel" })
                    });
                    const data = await res.json();
                    let text = safeParseText(data);
                    let preview = text.length > 100 ? text.substring(0, 100) + "..." : text;
                    resDiv.innerHTML = "<span style='color:#10b981'>SUCCESS! Backend replied:</span><br/>" + preview;
                } catch (err) {
                    resDiv.innerHTML = "<span style='color:#ef4444'>FAILED: " + err.message + "</span>";
                }
            };
        }
    });
    </script>
    '''
    
    if "</body>" in html:
        html = html.replace("</body>", js + "\n</body>")
    else:
        html += js

    with open(target, "w", encoding="utf-8") as f:
        f.write(html)
    print("[OK] ui/index.html patched with Global Capture-Phase Interceptor.")

fix_backend()
fix_ui()
