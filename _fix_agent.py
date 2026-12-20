import re
import os

def fix_main_py():
    if not os.path.exists("main.py"):
        print("[ERR] main.py not found")
        return

    with open("main.py", "r", encoding="utf-8") as f:
        code = f.read()

    # 1. Restore the actual scan logic (replacing the empty [] stub)
    real_scan = '''def _blocking_scan_tools():
    import os
    tools = []
    for root, dirs, files in os.walk("."):
        if "node_modules" in root or ".git" in root or "archive" in root or "dist" in root or "__pycache__" in root or "venv" in root:
            continue
        for file in files:
            if file.endswith((".py", ".js", ".html", ".json", ".md")):
                tools.append({"name": file, "path": os.path.join(root, file), "type": "file"})
    return tools[:100]'''
    
    code = re.sub(r'def _blocking_scan_tools\(\):.*?return \[\]', real_scan, code, flags=re.DOTALL)
    print("[OK] Restored real scan logic.")

    # 2. Convert async def to def if they don't use 'await' (fixes server freezing)
    lines = code.split('\n')
    converted_count = 0
    for i in range(len(lines)):
        if re.match(r'^\s*async def ', lines[i]):
            # Check the next 40 lines for an 'await' keyword
            block = '\n'.join(lines[i:i+40])
            if 'await ' not in block:
                lines[i] = lines[i].replace('async def ', 'def ')
                converted_count += 1
    
    code = '\n'.join(lines)
    print(f"[OK] Converted {converted_count} blocking async routes to sync (threaded) routes.")

    # 3. Add a global exception handler for the chat/agent to prevent infinite hangs
    if '@app.exception_handler' not in code:
        handler = '''
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Server Error: {str(exc)}"}
    )
'''
        # Insert after FastAPI initialization
        code = re.sub(r'(app\s*=\s*FastAPI\([^)]*\))', r'\1\nfrom fastapi.responses import JSONResponse\n' + handler, code, count=1)

    with open("main.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("[OK] main.py patched successfully.")

fix_main_py()
