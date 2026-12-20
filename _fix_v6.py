from pathlib import Path
import re
import json
import os

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
HTML = ROOT / "ui" / "index.html"
MAIN = ROOT / "main.py"

print("[1] Generating MASTER_BLUEPRINT.md (Unifying all gem os files)...")
blueprint = """# AI WORKSPACE OS - MASTER BLUEPRINT (Unified Specs)
# Consolidated from: gem os.txt, gem os 1.txt, gem os 2.docx, gem os 3.docx
# Duplicates removed. All features logically sequenced.

## 1. Core Architecture & Execution
- **Single Folder Rule:** Strictly `C:\\AI_Workspace`. No duplicates.
- **CMD-Only Rule:** All code modifications happen via CLI scripts. No manual GUI edits.
- **Task Pipeline:** User Input -> Intent Detection -> Orchestrator -> Specialist Agent -> Tool Router -> Permission Check -> Execution -> Verification -> Memory Update -> UI Display.
- **Event Bus:** Pub/Sub architecture for cross-module communication (Voice, Agent, Tools, Memory, UI).
- **State Machine:** IDLE -> LISTENING -> UNDERSTANDING -> PLANNING -> EXECUTING -> VERIFYING -> RESPONDING.

## 2. Multi-Agent Orchestration
- **Manager-Style Agents:** Coding, Research, Computer-Control, Web, File, Audio, Business.
- **Agents as Tools:** Agents can call sub-agents (e.g., Research Agent calls Web Scraper Agent).
- **Virtual Engineering Dept:** Senior Manager -> Frontend/Backend Dev -> QA -> Reviewer.

## 3. AI Models & Inference
- **Local Runtime:** Ollama (primary Windows target), vLLM (Linux/GPU server).
- **Model Router:** LiteLLM gateway to unify Ollama, OpenAI, Anthropic APIs.
- **Models:** Qwen 2.5/3.8, Llama 3.1, DeepSeek-R1, Whisper (STT), Kokoro (TTS).
- **Optimization:** GPTCache, LLMLingua (prompt compression), Outlines (structured JSON).

## 4. Memory Architecture (Strict Isolation)
- **Working Memory:** Current objective, temp files, errors.
- **Semantic Memory:** Verified facts, RAG documents (ChromaDB/Qdrant).
- **Episodic Memory:** Historical actions, tool calls, decisions.
- **Preference Memory:** User settings (English/Hinglish, strict verification).
- **Project Memory:** Codebase state, GitHub status, known issues.

## 5. Permission & Security Engine
- **Levels:** READ, WRITE, EXECUTE, NETWORK, DELETE, SYSTEM, FINANCIAL.
- **Autonomy:** Level 1 (Observe) -> Level 2 (Suggest) -> Level 3 (Approve) -> Level 4 (Autonomous).
- **Sandboxing:** Untrusted code runs in Docker.
- **Hard Block:** Disabled tools must be completely inaccessible.

## 6. Core UI (Command Center)
- **Panels:** Chat, Discussion, Research, Coding, Computer Control, Files, Image, Video, Audio, Business, Web, Memory, Tool Hub, Workflow, Security, Logs, Device Registry, Settings.
- **Response Modes:** Genius, PhD, Skill Master, Mental Blocks, Clarity (built-in prompt methodologies).
- **UI Controls:** Upload/Drag-drop, Copy/Paste, Convert, Compress, Edit, Export.
- **Keyboard:** Enter (execute), Ctrl+S (save), Ctrl+O (upload), Esc (cancel).

## 7. Tool & Repository Integration (Hub)
- All tools (OpenHands, Crawl4AI, ComfyUI, Langflow, etc.) must be registered.
- Each tool has an ON/OFF toggle, permission profile, and a UI button.
- **Auto-Incorporation:** User pastes a GitHub URL -> System inspects -> Sandboxes -> Tests -> Registers -> Updates UI.

## 8. Self-Upgradation & Bug Elimination
- **Gap Analysis:** If a task needs a missing library, system searches PyPI/GitHub, installs it, and registers it.
- **Real-time Bug Detector:** Monitors runtime exceptions, broken UI bindings, memory failures. Logs to `logs/errors/`.

## 9. Response Protocols
- **Evidence-Backed:** Never fabricate. Say "I couldn't verify this from an authoritative source."
- **Research Pipeline:** Search -> Collect -> Rank -> Cross-check -> Extract Facts -> Detect Contradictions -> Conclude.
- **Formatting:** Markdown, headings, citations.

## 10. Conversion, Compression, & Generation
- **Media:** FFmpeg backend. Convert images/video/audio/documents.
- **Generation:** ComfyUI (images), Wan 2.2 (video), SVD (video).
- **Editors:** Canva-style (Fabric.js), KineMaster-style (OpenCut).
- **Strict File Routing:** Upload binaries go to knowledge base. Upload text goes to context. Never garbled binary text.
"""
(ROOT / "MASTER_BLUEPRINT.md").write_text(blueprint, encoding="utf-8")
print("[1] MASTER_BLUEPRINT.md generated successfully.")

print("[2] Patching UI for Tool Hub and Timeout handling...")
html = HTML.read_text(encoding="utf-8")

# Fix Tool Hub loading
tool_js = """
(function(){
    var origFetch = window.fetch;
    window.fetch = function(url, opts) {
        return origFetch.apply(this, arguments).then(function(res) {
            if (String(url).indexOf('/api/tools/scan') !== -1 && res.ok) {
                return res.clone().json().then(function(data){
                    var container = document.querySelector('#panel-registry .content-area');
                    if(container) {
                        var list = data.tools || [];
                        var html = '<div style="padding:10px;">';
                        if(list.length === 0) html += '<p style="color:#94a3b8;">No tools found in ./tools directory. Add a repo to clone it.</p>';
                        list.forEach(function(t){
                            html += '<div style="background:#1e293b; padding:10px; margin-bottom:8px; border-radius:6px;">';
                            html += '<b>' + t.name + '</b><br><span style="font-size:12px; color:#cbd5e1;">' + (t.readme || 'No README') + '</span>';
                            html += '</div>';
                        });
                        html += '</div>';
                        container.innerHTML = html;
                    }
                    return res;
                });
            }
            return res;
        });
    };
    // Trigger it when the panel is opened
    document.querySelectorAll('.nav-item').forEach(function(nav) {
        nav.addEventListener('click', function() {
            if(nav.dataset.target === 'panel-registry') {
                setTimeout(function(){ origFetch('/api/tools/scan'); }, 500);
            }
        });
    });
})();
"""

# Fix Timeout Error Handling in Chat/Debate
timeout_js = """
(function(){
    var origFetch = window.fetch;
    window.fetch = function(url, opts) {
        return origFetch.apply(this, arguments).catch(function(err){
            if(err.toString().indexOf('timeout') !== -1 || err.toString().indexOf('LLM ERROR') !== -1) {
                alert("Local AI model timed out. Ensure Ollama is running (`ollama serve`).");
            }
            throw err;
        });
    };
})();
"""

# Inject these into HTML
inject = "<script>\n" + tool_js + "\n" + timeout_js + "\n</script>\n</body>"
if "origFetch = window.fetch" not in html:
    html = html.replace("</body>", inject)
    HTML.write_text(html, encoding="utf-8")
    print("[2] UI patched for Tool Hub & Timeouts.")

print("[3] Scanning for empty duplicate files to clean...")
removed = 0
for p in ROOT.glob("*.py"):
    if p.name not in ["main.py", "app.py"] and p.stat().st_size == 0:
        p.unlink()
        removed += 1
print(f"[3] Removed {removed} empty duplicate root python files.")

print("\\nDONE. Restart server now.")
