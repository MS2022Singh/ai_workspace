from pathlib import Path
import ast, re, time

# ============================================================
# 1. engine.py — force CPU mode + drop_params (line-ending safe)
# ============================================================
e = Path("core/llm/engine.py")
raw = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

# Add litellm.drop_params at top (handles \r\n)
if "drop_params" not in raw:
    raw = re.sub(r'(import\s+litellm\s*\r?\n)',
                 r'\1litellm.drop_params = True\n',
                 raw, count=1)
    print("[1a] engine.py: litellm.drop_params = True")

# Force num_gpu=0 in the acompletion call (CPU mode)
if "num_gpu" not in raw:
    # Match the acompletion( ... ) call
    m = re.search(
        r'(resp\s*=\s*await\s+litellm\.acompletion\()([\s\S]*?)(\n\s*\))',
        raw
    )
    if m:
        body = m.group(2).rstrip()
        if not body.endswith(","): body += ","
        new_body = body + "\n            num_gpu=0,\n        "
        raw = raw[:m.start()] + m.group(1) + new_body + m.group(3) + raw[m.end():]
        print("[1b] engine.py: num_gpu=0 forced (CPU mode)")
    else:
        print("[1b] WARNING: could not find acompletion call")

e.write_text(raw, encoding="utf-8")
ast.parse(raw)
print("[1c] engine.py OK")

# ============================================================
# 2. main.py — make /api/debate + /api/research return multi-key
# ============================================================
mp = Path("main.py")
msrc = mp.read_text(encoding="utf-8")

# Discussion/debate
pat_debate = re.compile(r'@app\.post\("/api/debate"\)[\s\S]*?(?=\n@app\.)', re.MULTILINE)
new_debate = '''@app.post("/api/debate")
async def debate_endpoint(payload: UniversalPayload):
    text = payload.get_text()
    if not text:
        return {"response": "Provide a topic.", "result": "empty", "debate": ""}
    response = await generate_response(
        user_input=f"Multi-agent discussion on: {text}. Present 3 distinct perspectives from Architect, Performance, and Consensus agents.",
        mode="phd"
    )
    return {
        "response": response, "result": response, "debate": response,
        "output": response, "text": response, "report": response, "status": "ok"
    }
'''
msrc, n1 = pat_debate.subn(lambda m: new_debate, msrc, count=1)

# Research
pat_research = re.compile(r'@app\.post\("/api/research"\)[\s\S]*?(?=\n@app\.)', re.MULTILINE)
new_research = '''@app.post("/api/research")
async def research_endpoint(payload: UniversalPayload):
    text = payload.get_text()
    if not text:
        return {"response": "Provide a topic.", "result": "empty", "report": ""}
    response = await generate_response(
        user_input=f"Write a PhD-level research report on: {text}. Use ## headings, bullet points, and a references section.",
        mode="phd"
    )
    return {
        "response": response, "result": response, "report": response,
        "output": response, "text": response, "status": "ok"
    }
'''
msrc, n2 = pat_research.subn(lambda m: new_research, msrc, count=1)
print(f"[2] main.py: debate={n1} research={n2} endpoints updated")

mp.write_text(msrc, encoding="utf-8")
ast.parse(msrc)
print("[2b] main.py OK")

# ============================================================
# 3. markdown_renderer.js — add Discussion + Research selectors
# ============================================================
mr = Path("ui/markdown_renderer.js")
mrsrc = mr.read_text(encoding="utf-8")

# Insert additional sweep targets inside the sweep() function
old_sweep = """    ['#panel-research .content-area','#panel-business .content-area',
     '#panel-scrape .content-area','#panel-coding .content-area'].forEach(function(sel){"""

new_sweep = """    ['#panel-research .content-area','#panel-business .content-area',
     '#panel-scrape .content-area','#panel-coding .content-area',
     '#panel-discussion .content-area','#panel-audio .content-area',
     '#panel-video .content-area','#panel-workflow .content-area',
     '#panel-security .content-area','#panel-memory .content-area'].forEach(function(sel){"""

if "panel-discussion .content-area" not in mrsrc:
    mrsrc = mrsrc.replace(old_sweep, new_sweep)
    # Also remove the JSON-only guard so ANY long text gets rendered
    mrsrc = mrsrc.replace(
        "if (t.indexOf('##') === -1 && t.indexOf('**') === -1) return;",
        "if (t.indexOf('##') === -1 && t.indexOf('**') === -1 && t.indexOf('```') === -1 && !/^\\s*[-•]\\s/m.test(t)) return;"
    )
    mr.write_text(mrsrc, encoding="utf-8")
    print("[3] markdown_renderer.js: expanded to 10 panels")
else:
    print("[3] SKIP: discussion selector already present")

# Cache-bust
p = Path("ui/index.html")
html = p.read_text(encoding="utf-8")
html = re.sub(r'<script src="/ui/markdown_renderer\.js[^"]*"></script>\s*', '', html)
tag = '<script src="/ui/markdown_renderer.js?v=' + str(int(time.time())) + '"></script>'
if '</body>' in html:
    html = html.replace('</body>', tag + '\n</body>', 1)
p.write_text(html, encoding="utf-8")
print("[4] index.html: markdown_renderer.js cache-busted")

print("\nDONE.")
