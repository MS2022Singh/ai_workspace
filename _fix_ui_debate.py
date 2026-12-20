import re
import os
import glob

def fix_ui():
    # 1. Find the chat/agent route in main.py
    chat_route = "/api/chat" # fallback default
    if os.path.exists("main.py"):
        with open("main.py", "r", encoding="utf-8") as f:
            code = f.read()
        
        # Look for routes containing keywords
        routes = re.findall(r'@app\.(?:get|post)\("([^"]+)"\)', code)
        for r in routes:
            if any(k in r.lower() for k in ["chat", "agent", "debate", "execute", "run"]):
                chat_route = r
                break
    print(f"[OK] Found backend route: {chat_route}")

    # 2. Inject the working JavaScript function
    js_patch = f"""
    <script>
    // Override the broken runDebate function
    window.runDebate = async function() {{
        const topicInput = document.getElementById('debateTopic');
        const topic = topicInput ? topicInput.value : 'General topic';
        const outBox = document.getElementById('discussionOutput') || document.getElementById('out-discussion');
        
        if (outBox) outBox.innerHTML = '<span style="color:#94a3b8;">Waiting for agent response...</span>';

        try {{
            const res = await fetch('{chat_route}', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ message: topic, prompt: topic, task: topic }})
            }});

            if (!res.ok) throw new Error(`HTTP ${{res.status}}: ${{res.statusText}}`);
            
            const data = await res.json();
            const reply = data.response || data.reply || data.message || data.result || JSON.stringify(data, null, 2);
            
            if (outBox) outBox.innerHTML = `<div style="color:#e2e8f0; white-space: pre-wrap;">${{reply}}</div>`;
        }} catch (err) {{
            if (outBox) outBox.innerHTML = `<span style="color:#ef4444;">Error: ${{err.message}}<br><br>Make sure the backend route {chat_route} exists and accepts POST requests.</span>`;
        }}
    }};
    </script>
    """

    # 3. Apply to all active index.html files
    patched = 0
    for f in glob.glob("**/index.html", recursive=True):
        # Skip unneeded directories
        if any(x in f for x in ["node_modules", "archive", "dist", "build", "_broken"]):
            continue
        
        try:
            with open(f, "r", encoding="utf-8") as file:
                content = file.read()
            
            # Check if this is the right file (contains the debate input or button)
            if "runDebate" in content or "Start Agent" in content:
                if "window.runDebate = async function()" not in content:
                    content = content.replace("</body>", js_patch + "\n</body>")
                    with open(f, "w", encoding="utf-8") as file:
                        file.write(content)
                    print(f"[PATCHED] {f}")
                    patched += 1
        except Exception:
            pass

    if patched == 0:
        print("[WARN] Could not find active index.html to patch. Check if the UI is compiled in a .js file.")

fix_ui()
