import re
from pathlib import Path

p = Path("main.py")
if not p.exists():
    print("ERROR: main.py not found. Are you in C:\\AI_Workspace\\ai_workspace_core ?")
    raise SystemExit(1)

# --- Step 1: Read as utf-8-sig to strip BOM if present ---
raw_bytes = p.read_bytes()
had_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
text = raw_bytes.decode("utf-8-sig")
print(f"BOM detected: {had_bom}")

# --- Step 2: Fix broken string literals caused by re.subn backslash-eating ---
# Pattern 1: `preview = "` followed by a raw newline (should be `preview = "\n\n"...`)
# We rewrite the ENTIRE /api/scrape endpoint to be safe.

def fix_scrape(src):
    pattern = re.compile(
        r'@app\.post\("/api/scrape"\)[\s\S]*?(?=\n@app\.(post|get)\()',
        re.MULTILINE
    )
    replacement = '''@app.post("/api/scrape")
async def scrape_endpoint(payload: UniversalPayload):
    import requests
    from bs4 import BeautifulSoup
    url = payload.get_text()
    if not url.startswith("http"):
        return {"response": "Provide a URL.", "result": "not_a_url"}
    try:
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"})
        soup = BeautifulSoup(r.text, "html.parser")
        title = soup.title.string if soup.title else "(no title)"
        headings = [h.get_text().strip() for h in soup.find_all(["h1", "h2", "h3"])][:10]
        paragraphs = [x.get_text().strip() for x in soup.find_all("p") if x.get_text().strip()][:8]
        preview = " ".join(paragraphs)[:1500]
        return {
            "status": "ok",
            "url": url,
            "title": title,
            "headings": headings,
            "preview": preview,
            "response": "Scraped " + url + " | Title: " + title + " | Headings: " + str(len(headings)),
            "result": "scrape_complete"
        }
    except Exception as e:
        return {"response": "Scrape failed: " + str(e), "result": "error"}
'''
    new_src, n = pattern.subn(replacement, src, count=1)
    return new_src, n

text, n1 = fix_scrape(text)
print(f"Scrape endpoint rewrites: {n1}")

# --- Step 3: General repair for other `= "` broken lines ---
lines = text.split("\n")
out = []
i = 0
generic_fixes = 0
while i < len(lines):
    line = lines[i]
    # Detect a line ending in `= "` or `: "` with NO closing quote on the SAME line
    # (i.e., the closing quote got eaten by a real newline)
    stripped = line.rstrip()
    if stripped.endswith('= "') and (i + 1 < len(lines)):
        nxt = lines[i + 1].rstrip()
        # If next line starts with a closing quote, merge with \n
        if nxt.startswith('"'):
            merged = stripped + '\\n' + nxt[1:]  # put \n literal, strip extra quote
            out.append(merged)
            generic_fixes += 1
            i += 2
            continue
    out.append(line)
    i += 1

text = "\n".join(out)
print(f"Generic broken-string fixes: {generic_fixes}")

# --- Step 4: Write back as utf-8 WITHOUT BOM ---
p.write_text(text, encoding="utf-8")
print("Wrote main.py as utf-8 (no BOM)")

# --- Step 5: Verify ---
import ast
try:
    ast.parse(text)
    print("VERIFY: main.py syntax OK")
except SyntaxError as e:
    print(f"VERIFY: still broken at line {e.lineno}: {e.msg}")
    ctx_lines = text.split("\n")
    for k in range(max(0, e.lineno - 3), min(len(ctx_lines), e.lineno + 2)):
        marker = " >> " if k + 1 == e.lineno else "    "
        print(f"{marker}{k+1}: {ctx_lines[k]}")
