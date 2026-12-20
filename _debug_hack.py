import os
import re

def patch_ui():
    target = "ui/index.html"
    if not os.path.exists(target):
        print(f"[ERR] Could not find {target}")
        return

    print(f"[FOUND] Patching {target}...")
    
    with open(target, "r", encoding="utf-8") as f:
        html = f.read()

    # Remove any previous bad script injections
    html = re.sub(r'<script>\s*// FORCE OVERRIDE.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Catch any silent JS crashes.*?</script>', '', html, flags=re.DOTALL)
    
    js_patch = """
    <script>
    // 1. Catch ANY silent JavaScript errors
    window.onerror = function(msg, url, line) {
        alert("CRITICAL FRONTEND ERROR: " + msg + "\\nLine: " + line);
        return false;
    };

    // 2. Create a Floating Debug Panel so we can see what's happening
    document.addEventListener("DOMContentLoaded", function() {
        let debugPanel = document.createElement("div");
        debugPanel.style.cssText = "position:fixed; bottom:10px; right:10px; z-index:99999; background:#1e293b; color:#fff; padding:15px; border:2px solid #3b82f6; border-radius:8px; box-shadow: 0 4px 6px rgba(0,0,0,0.5); font-family:sans-serif; width:300px;";
        debugPanel.innerHTML = `
            <h4 style="margin:0 0 10px 0; font-size:14px; color:#60a5fa;">🛠️ Backend Connection Test</h4>
            <button id="test-backend-btn" style="background:#3b82f6; color:white; border:none; padding:8px 12px; border-radius:4px; cursor:pointer; width:100%; font-weight:bold;">Force POST to /api/chat</button>
            <div id="test-result" style="margin-top:10px; font-size:12px; color:#94a3b8; word-break:break-all;">Waiting for test...</div>
        `;
        document.body.appendChild(debugPanel);

        // 3. Attach the test function
        document.getElementById("test-backend-btn").onclick = async function() {
            let resDiv = document.getElementById("test-result");
            resDiv.innerHTML = "Sending POST...";
            
            try {
                let response = await fetch("/api/chat", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ message: "Test prompt from debug button" })
                });
                
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                let data = await response.json();
                resDiv.innerHTML = "<span style='color:#10b981'>SUCCESS! Backend replied:</span><br/>" + data.response.substring(0, 100) + "...";
            } catch (err) {
                resDiv.innerHTML = "<span style='color:#ef4444'>FAILED: " + err.message + "</span>";
            }
        };

        // 4. Hijack all "Execute" or "Start" buttons to use our working function
        let buttons = document.querySelectorAll("button");
        buttons.forEach(function(btn) {
            let text = btn.innerText.toLowerCase();
            if (text.includes("execute") || text.includes("start agent") || text.includes("debate")) {
                btn.onclick = function(e) {
                    e.preventDefault();
                    document.getElementById("test-backend-btn").click(); // Trigger our working test
                    
                    // Also try to put it in the main output box
                    let outBox = document.getElementById('discussionOutput') || document.getElementById('out-discussion');
                    if (outBox) outBox.innerHTML = "Sending request to backend... (Check floating debug panel)";
                };
            }
        });
    });
    </script>
    """
    
    if "</body>" in html:
        html = html.replace("</body>", js_patch + "\n</body>")
    else:
        html += js_patch

    with open(target, "w", encoding="utf-8") as f:
        f.write(html)
        
    print(f"[SUCCESS] Patched {target} with Debug Panel and Force Handler.")

patch_ui()
