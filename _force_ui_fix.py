import os
import re

def find_served_html():
    # 1. Check main.py for StaticFiles mount
    if os.path.exists("main.py"):
        with open("main.py", "r", encoding="utf-8") as f:
            code = f.read()
        
        # Look for app.mount
        mount_match = re.findall(r'StaticFiles\(directory\s*=\s*["\']([^"\']+)["\']', code)
        for d in mount_match:
            idx = os.path.join(d, "index.html")
            if os.path.exists(idx):
                return idx
        
        # Look for FileResponse
        file_match = re.search(r'FileResponse\(["\']([^"\']+\.html)["\']', code)
        if file_match:
            return file_match.group(1)

    # 2. Fallbacks (most common paths)
    for p in ["ui/frontend/index.html", "frontend/index.html", "static/index.html", "ui/index.html", "index.html"]:
        if os.path.exists(p):
            return p
    return None

def patch_ui():
    target = find_served_html()
    if not target:
        print("[ERR] Could not find the served index.html. Check your main.py static file mounting.")
        return

    print(f"[FOUND] The active UI file being served is: {target}")
    
    with open(target, "r", encoding="utf-8") as f:
        html = f.read()

    # Remove previous bad patches if any exist
    html = re.sub(r'<script>\s*// FORCE OVERRIDE.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Override the broken runDebate function.*?</script>', '', html, flags=re.DOTALL)
    
    js_patch = """
    <script>
    // Catch any silent JS crashes and show them
    window.onerror = function(msg, url, line) {
        alert("FRONTEND CRASH: " + msg + "\\nLine: " + line);
        return false;
    };

    window.forceChat = function() {
        let topic = "audio dsp architecture";
        let input = document.getElementById('debateTopic');
        if (input) topic = input.value;

        let outBox = document.getElementById('discussionOutput') || document.getElementById('out-discussion');
        if (outBox) outBox.innerHTML = "Processing... (Connecting to backend)";

        // Use XMLHttpRequest for maximum compatibility
        let xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/chat", true);
        xhr.setRequestHeader("Content-Type", "application/json");
        
        xhr.onreadystatechange = function() {
            if (xhr.readyState === 4) {
                if (xhr.status === 200) {
                    try {
                        let res = JSON.parse(xhr.responseText);
                        if (outBox) outBox.innerHTML = "<pre style='white-space:pre-wrap;color:#fff;font-family:inherit;'>" + (res.response || xhr.responseText) + "</pre>";
                    } catch(e) {
                        if (outBox) outBox.innerHTML = "<span style='color:red'>JSON Parse Error: " + xhr.responseText + "</span>";
                    }
                } else {
                    if (outBox) outBox.innerHTML = "<span style='color:red'>Server Error " + xhr.status + ": " + xhr.responseText + "</span>";
                }
            }
        };
        
        xhr.send(JSON.stringify({message: topic, prompt: topic}));
    };

    // Force attach the function to the button when the page loads
    document.addEventListener("DOMContentLoaded", function() {
        let buttons = document.querySelectorAll("button");
        buttons.forEach(function(btn) {
            if (btn.innerText.includes("Start Agent") || btn.innerText.includes("Debate") || btn.innerText.includes("Execute")) {
                btn.onclick = function(e) {
                    e.preventDefault();
                    window.forceChat();
                };
                btn.setAttribute("onclick", "window.forceChat()");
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
        
    print(f"[SUCCESS] Patched {target} with robust button binding and error catching.")

patch_ui()
