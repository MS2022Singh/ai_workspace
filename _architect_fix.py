import os
import re

def patch_main():
    if not os.path.exists("main.py"): return
    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()

    # Remove previous bad injections
    code = re.sub(r'@app\.post\("/api/chat"\).*?(?=@app\.|$)', '', code, flags=re.DOTALL)
    
    # The Core Engine Architecture (State Machine, Event Bus, Memory, Orchestrator)
    core_engine = '''
import asyncio
import time
import uuid
import httpx
from fastapi.responses import JSONResponse

class EventBus:
    def __init__(self):
        self.listeners = {}
    def subscribe(self, event_type, callback):
        if event_type not in self.listeners: self.listeners[event_type] = []
        self.listeners[event_type].append(callback)
    def emit(self, event_type, data):
        print(f"[EVENT] {event_type} - {data}")
        if event_type in self.listeners:
            for cb in self.listeners[event_type]: cb(data)

class MemoryManager:
    def __init__(self):
        self.working = {}
        self.semantic = []
        self.episodic = []
        self.preferences = {"language": "English", "mode": "technical"}
    def set_working(self, key, value): self.working[key] = value
    def log_episodic(self, action, result): self.episodic.append({"time": time.time(), "action": action, "result": result})

class StateMachine:
    def __init__(self, event_bus):
        self.state = "IDLE"
        self.bus = event_bus
    def transition(self, new_state):
        print(f"[STATE] {self.state} -> {new_state}")
        self.state = new_state
        self.bus.emit("STATE_CHANGED", {"new_state": new_state})

class Orchestrator:
    def __init__(self):
        self.bus = EventBus()
        self.memory = MemoryManager()
        self.sm = StateMachine(self.bus)

    async def process_request(self, prompt: str, model: str = "qwen2.5-coder:7b"):
        self.bus.emit("INTENT_DETECTED", {"prompt": prompt})
        self.memory.set_working("current_prompt", prompt)
        
        self.sm.transition("PLANNING")
        agent_type = "chat"
        if "code" in prompt.lower() or "python" in prompt.lower(): agent_type = "coding"
        if "research" in prompt.lower(): agent_type = "research"
        
        self.sm.transition("EXECUTING")
        self.bus.emit("AGENT_STARTED", {"agent": agent_type})
        
        try:
            # Connect to local Ollama
            async with httpx.AsyncClient() as client:
                res = await client.post("http://127.0.0.1:11434/api/generate", json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False
                }, timeout=120.0)
                
                self.sm.transition("VERIFYING")
                response_data = res.json()
                text = response_data.get("response", "No response generated.")
                
                self.bus.emit("TOOL_EXECUTED", {"tool": "ollama", "status": "success"})
                self.memory.log_episodic(agent_type, "success")
                
                self.sm.transition("RESPONDING")
                return {"response": text, "agent": agent_type, "status": "ok"}
        except Exception as e:
            self.sm.transition("IDLE")
            self.bus.emit("TASK_FAILED", {"error": str(e)})
            return {"response": f"Backend Error: {str(e)}", "status": "error"}
        finally:
            self.sm.transition("IDLE")

orchestrator = Orchestrator()

@app.post("/api/orchestrate")
async def api_orchestrate(payload: dict):
    prompt = payload.get("prompt") or payload.get("message") or "Hello"
    result = await orchestrator.process_request(prompt)
    return result

'''
    # Insert the engine after FastAPI initialization
    match = re.search(r'app\s*=\s*FastAPI\([^)]*\)', code)
    if match:
        code = code[:match.end()] + "\n\n" + core_engine + "\n\n" + code[match.end():]
    else:
        code += "\n\napp = FastAPI()\n" + core_engine

    with open("main.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("[OK] main.py patched with Core Engine Architecture & /api/orchestrate")

def patch_ui():
    target = "ui/index.html"
    if not os.path.exists(target): return

    with open(target, "r", encoding="utf-8") as f:
        html = f.read()

    # Remove ALL previous bad patches to prevent conflicts
    html = re.sub(r'<script>\s*// FORCE OVERRIDE.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Patch for Tool Registry.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// Catch any silent.*?</script>', '', html, flags=re.DOTALL)
    html = re.sub(r'<script>\s*// AI WORKSPACE OS - CORE FRONTEND ROUTER.*?</script>', '', html, flags=re.DOTALL)

    js = '''
    <script>
    // ==========================================
    // AI WORKSPACE OS - ROBUST FRONTEND ROUTER
    // ==========================================
    
    window.onerror = function(msg, url, line) {
        console.error("FRONTEND ERROR: " + msg + " Line: " + line);
        return false;
    };

    async function sendPrompt(prompt, outputBox) {
        if (!outputBox) {
            outputBox = document.createElement('div');
            outputBox.style.cssText = "margin-top:15px;padding:15px;background:#0f172a;border:1px solid #334155;border-radius:8px;color:#e2e8f0;font-family:sans-serif;font-size:14px;line-height:1.6;";
        }
        
        outputBox.innerHTML = `<div style="color:#94a3b8;margin-bottom:8px;font-weight:bold;">> ${prompt}</div>
                               <div id="loading-indicator" style="color:#3b82f6;font-style:italic;">Orchestrator is thinking...</div>`;
        
        try {
            const res = await fetch('/api/orchestrate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt: prompt })
            });
            
            if (!res.ok) throw new Error("HTTP " + res.status);
            const data = await res.json();
            
            // Safely extract the text from the response
            let text = data.response || data.reply || data.message || JSON.stringify(data);
            
            outputBox.innerHTML = `<div style="color:#94a3b8;margin-bottom:8px;font-weight:bold;">> ${prompt}</div>
                                   <div style="white-space:pre-wrap;">${text}</div>`;
        } catch (err) {
            outputBox.innerHTML = `<div style="color:#ef4444;font-weight:bold;">Error: ${err.message}</div>`;
        }
    }

    // Wait for DOM to load, then hijack all action buttons
    document.addEventListener("DOMContentLoaded", () => {
        const buttons = document.querySelectorAll("button");
        buttons.forEach(btn => {
            const text = (btn.innerText || btn.value || "").toLowerCase();
            
            // Target any button that triggers an action
            if (text.includes("execute") || text.includes("start") || text.includes("send") || text.includes("run") || text.includes("debate")) {
                
                // Clone the button to destroy the original broken event listeners
                const newBtn = btn.cloneNode(true);
                btn.parentNode.replaceChild(newBtn, btn);
                
                newBtn.addEventListener("click", (e) => {
                    e.preventDefault();
                    
                    // Find the closest input field
                    let prompt = "Execute default task";
                    const container = newBtn.closest('.card, .panel, .content-area, .view-panel') || document.body;
                    const input = container.querySelector('input[type="text"], textarea');
                    if (input && input.value) prompt = input.value;
                    
                    // Find the closest output box
                    let outputBox = container.querySelector('.output-box, #discussionOutput, #out-discussion, .chat-messages');
                    if (!outputBox) {
                        outputBox = document.createElement('div');
                        newBtn.parentNode.insertBefore(outputBox, newBtn.nextSibling);
                    }
                    
                    sendPrompt(prompt, outputBox);
                });
            }
        });
        
        // Fix the floating debug panel if it exists
        const debugBtn = document.getElementById('test-backend-btn');
        if (debugBtn) {
            debugBtn.onclick = async () => {
                const resDiv = document.getElementById('test-result');
                resDiv.innerHTML = "Sending POST...";
                try {
                    const res = await fetch('/api/orchestrate', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ prompt: "Test prompt from debug panel" })
                    });
                    const data = await res.json();
                    let text = data.response || data.reply || JSON.stringify(data);
                    resDiv.innerHTML = "<span style='color:#10b981'>SUCCESS! Backend replied:</span><br/>" + text.substring(0, 100) + "...";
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
    print("[OK] ui/index.html patched with robust Frontend Router")

print("--- Patching Core Backend Engine ---")
patch_main()
print("\n--- Patching Unified Frontend Router ---")
patch_ui()
