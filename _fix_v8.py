from pathlib import Path
import re
import json

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"
HTML = ROOT / "ui" / "index.html"
ENGINE = ROOT / "core" / "llm" / "engine.py"
IMG_GEN = ROOT / "core" / "media" / "image_gen.py"

print("[1] Injecting Prompt Methodologies into core/llm/engine.py...")

# 1. Update the LLM Engine to use the 7 Prompt Methodologies from the Blueprint
engine_code = '''import os
import litellm

# Default to the smallest, fastest local model
DEFAULT_MODEL = "ollama/llama3.2:3b"

# The 7 Prompt Methodologies from MASTER_BLUEPRINT.md
PROMPT_MODES = {
    "genius": "Break down the concept using advanced analogies, real-world applications, counterexamples, and multiple perspectives. Test the user's understanding with expert-level questions.",
    "skill_master": "Assume you are a master of this skill with 20+ years of experience. Reverse-engineer the process and build a day-by-day plan to reach that level using only free resources.",
    "mental_blocks": "Analyze this like a cognitive scientist. Identify root causes, behavioral patterns, and design a habit loop to eliminate the issue.",
    "clarity": "Explain step-by-step using metaphors, visual imagery, and real-world examples. Create a mental shortcut or framework to remember it forever.",
    "phd": "Teach this from first principles, explain all foundational theories, include historical evolution, and provide key papers/books for further study. Write in full, detailed paragraphs. Do NOT use bullet points.",
    "mental_frameworks": "Build a custom mental model or decision framework that simplifies how to approach, evaluate, and improve over time like a pro.",
    "brain_30d": "Design a practical 30-day brain upgrade program including high-IQ routines, mind-expanding prompts, memory techniques, and strategic rest."
}

def generate_response(prompt, system_prompt=None, mode="default"):
    if not system_prompt:
        system_prompt = "You are the AI Workspace OS. You are calm, highly competent, and technically precise. Answer accurately and cite sources when applicable."
    
    # Inject the Prompt Methodology if a mode is selected
    if mode in PROMPT_MODES:
        system_prompt += f"\\n\\nRESPONSE FRAMEWORK ({mode.upper()}):\\n{PROMPT_MODES[mode]}"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt}
    ]
    
    try:
        response = litellm.completion(
            model=DEFAULT_MODEL,
            messages=messages,
            timeout=300 # 5 minutes to allow for slow CPU generation
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"[LLM ERROR] {str(e)}\\nTry running `ollama serve` if not already running."
'''
ENGINE.write_text(engine_code, encoding="utf-8")
print("  -> Engine updated with Prompt Methodologies.")

print("[2] Rewriting Backend Endpoints in main.py for Research & Debate...")
src = MAIN.read_text(encoding="utf-8")

# Replace /api/research
research_pattern = re.compile(r'@app\.post\("/api/research"\)[\s\S]*?(?=@app\.post|@app\.get)')
new_research = '''@app.post("/api/research")
async def research_agent(payload: dict):
    topic = payload.get("topic", "")
    from core.llm.engine import generate_response
    # Force the PhD mode to get long paragraphs
    res = generate_response(topic, mode="phd")
    return {"status": "ok", "output": res}

'''
if research_pattern.search(src):
    src = research_pattern.sub(new_research, src)

# Replace /api/debate
debate_pattern = re.compile(r'@app\.post\("/api/debate"\)[\s\S]*?(?=@app\.post|@app\.get)')
new_debate = '''@app.post("/api/debate")
async def debate_agent(payload: dict):
    topic = payload.get("topic", "")
    from core.llm.engine import generate_response
    sys_prompt = "Simulate a panel of 3 experts (Architect, Performance, Consensus) debating the topic. Write their debate as a flowing transcript with long paragraphs."
    res = generate_response(topic, system_prompt=sys_prompt)
    return {"status": "ok", "output": res}

'''
if debate_pattern.search(src):
    src = debate_pattern.sub(new_debate, src)

# Fix Tool Scan Endpoint to always return a list
tool_pattern = re.compile(r'@app\.get\("/api/tools/scan"\)[\s\S]*?(?=@app\.post|@app\.get|@app\.middleware)')
new_tool_scan = '''@app.get("/api/tools/scan")
async def tools_scan_ep():
    from core.tools.tool_scanner import scan as tools_scan
    try:
        tools = tools_scan()
        return {"status": "ok", "tools": tools}
    except Exception as e:
        return {"status": "error", "tools": [], "msg": str(e)}

'''
if tool_pattern.search(src):
    src = tool_pattern.sub(new_tool_scan, src)

MAIN.write_text(src, encoding="utf-8")
print("  -> Backend endpoints updated.")

print("[3] Fixing Tool Hub UI infinite loading in index.html...")
html = HTML.read_text(encoding="utf-8")

# Remove the broken old JS and inject a robust fetcher
old_js_start = html.find("// Trigger it when the panel is opened")
old_js_end = html.find("})();", old_js_start)

if old_js_start != -1:
    # We will replace the tool hub logic by injecting a global function that the UI calls
    robust_js = """
    window.fetchTools = function() {
        var container = document.querySelector('#panel-registry .content-area');
        if(!container) return;
        container.innerHTML = '<div style="padding:20px; color:#94a3b8;">Scanning local tools directory...</div>';
        fetch('/api/tools/scan')
            .then(function(r){ return r.json(); })
            .then(function(data){
                var html = '<div style="padding:10px;">';
                if(!data.tools || data.tools.length === 0) {
                    html += '<div style="background:#1e293b; padding:15px; border-radius:8px; color:#cbd5e1;">';
                    html += '<b>No local tools found.</b><br>Paste a GitHub URL above to auto-clone and register a tool.';
                    html += '</div>';
                } else {
                    data.tools.forEach(function(t){
                        html += '<div style="background:#1e293b; padding:15px; margin-bottom:10px; border-radius:8px; border-left:4px solid #3b82f6;">';
                        html += '<b style="color:#60a5fa;">' + t.name + '</b><br>';
                        html += '<span style="font-size:12px; color:#cbd5e1;">' + (t.readme || 'No README provided.') + '</span>';
                        html += '</div>';
                    });
                }
                html += '</div>';
                container.innerHTML = html;
            }).catch(function(e){
                container.innerHTML = '<div style="color:#ef4444; padding:20px;">Error loading tools: ' + e + '</div>';
            });
    };
    
    // Call it when the nav item is clicked
    document.querySelectorAll('.nav-item').forEach(function(nav) {
        nav.addEventListener('click', function() {
            if(nav.dataset.target === 'panel-registry') {
                setTimeout(window.fetchTools, 100);
            }
        });
    });
    """

    # Replace the old block with the new robust one
    html = html[:old_js_start] + robust_js + html[old_js_end:]

HTML.write_text(html, encoding="utf-8")
print("  -> Tool Hub UI patched.")

print("[4] Upgrading Image Studio local fallback in core/media/image_gen.py...")
img_code = '''import os, uuid, base64, textwrap
from PIL import Image, ImageDraw, ImageFont
import pathlib

BASE = pathlib.Path(__file__).resolve().parents[2]
OUT = BASE / "workspace_downloads"
OUT.mkdir(parents=True, exist_ok=True)
FONT_DIR = pathlib.Path(os.environ.get("WINDIR", r"C:\\Windows")) / "Fonts"
FONT_REG = str(FONT_DIR / "segoeui.ttf")
FONT_BOLD = str(FONT_DIR / "segoeuib.ttf")

def render_card(prompt: str, style="photorealistic", width=1024, height=576):
    # Adjust dimensions based on style/resolution request
    if width > 1920: width = 1920
    if height > 1080: height = 1080
    
    img = Image.new("RGB", (width, height), (20, 24, 32))
    d = ImageDraw.Draw(img)
    try:
        f_title = ImageFont.truetype(FONT_BOLD, 30)
        f_body  = ImageFont.truetype(FONT_REG, 20)
    except OSError:
        f_title = f_body = ImageFont.load_default()
    
    # Draw a stylistic banner based on the requested style
    if style == "photorealistic":
        d.rectangle([(0, 0), (width, 64)], fill=(20, 80, 120))
    elif style == "cyberpunk":
        d.rectangle([(0, 0), (width, 64)], fill=(120, 20, 120))
    else:
        d.rectangle([(0, 0), (width, 64)], fill=(40, 90, 160))
        
    d.text((20, 16), f"Generated Image: {style.upper()}", font=f_title, fill=(255, 255, 255))
    
    wrapped = textwrap.fill(prompt, width=72)
    d.multiline_text((30, 100), wrapped, font=f_body, fill=(230, 230, 230), spacing=6)
    d.text((30, height - 40), "AI Workspace - Local Fallback Renderer (0 Cost)", font=f_body, fill=(140, 140, 160))
    
    path = OUT / (uuid.uuid4().hex + ".png")
    img.save(str(path), "PNG")
    b64 = base64.b64encode(path.read_bytes()).decode()
    return "data:image/png;base64," + b64, str(path)
'''
IMG_GEN.write_text(img_code, encoding="utf-8")
print("  -> Local image renderer upgraded for styles.")

print("\\nDONE. All changes applied. Restart server now.")
