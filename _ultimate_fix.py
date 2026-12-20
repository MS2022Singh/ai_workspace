import os
import re
import glob

def patch_backend():
    if not os.path.exists("main.py"):
        return
    
    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()

    # Check if we have a chat endpoint
    if "/api/chat" not in code:
        chat_endpoint = '''
import httpx
@app.post("/api/chat")
def api_chat(payload: dict):
    prompt = payload.get("message") or payload.get("prompt") or str(payload)
    try:
        # Connect to your local Ollama instance
        res = httpx.post("http://127.0.0.1:11434/api/generate", json={
            "model": "qwen2.5-coder:7b",
            "prompt": prompt,
            "stream": False
        }, timeout=120.0)
        return {"response": res.json().get("response", "No response generated.")}
    except Exception as e:
        return {"response": f"Backend Error connecting to Ollama: {str(e)}"}

'''
        # Insert before the first @app.get or at the end
        if "@app.get" in code:
            code = code.replace("@app.get", chat_endpoint + "@app.get", 1)
        else:
            code += "\n" + chat_endpoint
            
        with open("main.py", "w", encoding="utf-8") as f:
            f.write(code)
        print("[OK] Added /api/chat endpoint to main.py")

def patch_frontend():
    js_patch = """
    <script>
    // FORCE OVERRIDE the broken frontend function
    window.runDebate = async function() {
        const topicInput = document.getElementById('debateTopic');
        const topic = topicInput ? topicInput.value : 'General topic';
        const outBox = document.getElementById('discussionOutput');
        
        if (outBox) outBox.innerHTML = '<span style="color:#94a3b8;">Waiting for agent response...</span>';

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: topic })
            });

            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            
            const data = await res.json();
            if (outBox) outBox.innerHTML = `<pre style="white-space: pre-wrap; color:#e2e8f0;">${data.response}</pre>`;
        } catch (err) {
            if (outBox) outBox.innerHTML = `<span style="color:#ef4444;">Frontend Error: ${err.message}</span>`;
        }
    };
    // Alias for the Start Agent button just in case
    window.startAgent = window.runDebate;
    </script>
    """

    patched_files = 0
    # Find all html files recursively
    for f in glob.glob("**/*.html", recursive=True):
        if any(x in f for x in ["node_modules", "archive", "dist", "build", "_broken"]):
            continue
        
        try:
            with open(f, "r", encoding="utf-8") as file:
                content = file.read()
            
            # Find the exact active file
            if "debateTopic" in content or "discussionOutput" in content or "Start Agent" in content:
                # Remove previous bad injections if they exist
                content = re.sub(r'<script>\s*// Override the broken runDebate function.*?</script>', '', content, flags=re.DOTALL)
                content = re.sub(r'<script>\s*// Patch for Tool Registry Hang.*?</script>', '', content, flags=re.DOTALL)
                content = re.sub(r'<script>\s*// FORCE OVERRIDE the broken frontend function.*?</script>', '', content, flags=re.DOTALL)
                
                # Insert the new one right before closing body
                if "</body>" in content:
                    content = content.replace("</body>", js_patch + "\n</body>")
                    with open(f, "w", encoding="utf-8") as file:
                        file.write(content)
                    print(f"[PATCHED UI]: {f}")
                    patched_files += 1
        except Exception:
            pass
            
    if patched_files == 0:
        print("[WARN] Could not find the active HTML file with the Discussion Stream UI.")

print("--- Patching Backend ---")
patch_backend()
print("\n--- Patching Frontend ---")
patch_frontend()
