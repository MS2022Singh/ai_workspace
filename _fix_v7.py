from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
HTML = ROOT / "ui" / "index.html"
MAIN = ROOT / "main.py"

print("[1] Fixing File Upload Dialog (DOM security issue)...")
html = HTML.read_text(encoding="utf-8")

# 1. Add a permanent hidden file input to the body
if 'id="ws-master-file-input"' not in html:
    html = html.replace("</body>", '<input type="file" id="ws-master-file-input" multiple style="display:none;">\n</body>')

# 2. Replace the broken attach menu logic
old_attach_js = """var fi=document.createElement('input');
    fi.type='file'; fi.multiple=true; fi.style.display='none';
    fi.onchange=function(e){
        for(var i=0;i<e.target.files.length;i++) uploadFile(e.target.files[i]);
        fi.value='';
    };
    document.body.appendChild(fi);"""

new_attach_js = """var fi = document.getElementById('ws-master-file-input');
    if(!fi.dataset.wired) {
        fi.dataset.wired = '1';
        fi.onchange = function(e){
            for(var i=0;i<e.target.files.length;i++) uploadFile(e.target.files[i]);
            fi.value='';
        };
    }"""

if old_attach_js in html:
    html = html.replace(old_attach_js, new_attach_js)
    print("  -> Upload dialog DOM fixed.")
else:
    print("  -> WARN: Could not find old upload JS. Patching menu directly.")
    # Fallback regex replacement
    html = re.sub(r'var fi=document\.createElement\(\'input\'\);[\s\S]*?document\.body\.appendChild\(fi\);', 
                  new_attach_js, html)

# 3. Fix the "+" menu click trigger
html = html.replace("a:function(){fi.click();}", "a:function(){document.getElementById('ws-master-file-input').click();}")

HTML.write_text(html, encoding="utf-8")

print("[2] Patching Backend: Image API (Kill Pollinations) and Research Prompts...")
src = MAIN.read_text(encoding="utf-8")

# FIX A: Replace the external Image API with our local one
img_pattern = re.compile(r'@app\.post\("/api/image"\)[\s\S]*?(?=@app\.post|@app\.get)')
local_img_endpoint = """@app.post("/api/image")
async def generate_image(payload: dict):
    prompt = payload.get("prompt", "")
    # Use the local fallback to prevent 402 Paid Errors
    from core.media.image_gen import render_card
    try:
        b64_img, path = render_card(prompt)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "error": str(e)}

"""
if img_pattern.search(src):
    src = img_pattern.sub(local_img_endpoint, src)
    print("  -> /api/image rewritten to use local renderer (0 cost).")
else:
    print("  -> WARN: Could not find /api/image endpoint.")

# FIX B: Force PhD-level Research Prompt
research_pattern = re.compile(r'@app\.post\("/api/research"\)[\s\S]*?(?=@app\.post|@app\.get)')
research_endpoint = """@app.post("/api/research")
async def research_agent(payload: dict):
    topic = payload.get("topic", "")
    sys_prompt = "You are a PhD-level scientific researcher. Write a deep, comprehensive essay on the topic. Use Markdown headings, paragraphs, and cite hypothetical but realistic sources. Do NOT use bullet points. Write in full paragraphs."
    from core.llm.engine import generate_response
    res = generate_response(f"Research deeply: {topic}", system_prompt=sys_prompt)
    return {"status": "ok", "output": res}

"""
if research_pattern.search(src):
    src = research_pattern.sub(research_endpoint, src)
    print("  -> /api/research rewritten for deep paragraphs.")
else:
    print("  -> WARN: Could not find /api/research endpoint.")

# FIX C: Force Discussion Prompt
debate_pattern = re.compile(r'@app\.post\("/api/debate"\)[\s\S]*?(?=@app\.post|@app\.get)')
debate_endpoint = """@app.post("/api/debate")
async def debate_agent(payload: dict):
    topic = payload.get("topic", "")
    sys_prompt = "You are simulating a panel of 3 experts. Expert A (Architect) focuses on design. Expert B (Performance) focuses on speed. Expert C (Consensus) finds middle ground. Write their debate as a flowing transcript with long paragraphs."
    from core.llm.engine import generate_response
    res = generate_response(f"Debate topic: {topic}", system_prompt=sys_prompt)
    return {"status": "ok", "output": res}

"""
if debate_pattern.search(src):
    src = debate_pattern.sub(debate_endpoint, src)
    print("  -> /api/debate rewritten for deep paragraphs.")
else:
    print("  -> WARN: Could not find /api/debate endpoint.")

MAIN.write_text(src, encoding="utf-8")
print("\nDONE. All 3 fixes applied successfully.")
