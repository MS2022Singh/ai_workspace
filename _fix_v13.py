from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"

print("Reading main.py...")
src = MAIN.read_text(encoding="utf-8")

# 1. Remove the broken handler (above the app definition)
broken_handler_pattern = re.compile(
    r'from fastapi\.responses import JSONResponse\s*'
    r'@app\.exception_handler\(Exception\)\s*'
    r'async def global_exception_handler\(request, exc\):\s*'
    r'return JSONResponse\(status_code=500, content=\{"status": "error", "output": str\(exc\)\}\)\s*'
)
src = broken_handler_pattern.sub("", src)

# 2. Find the app definition
app_def_match = re.search(r'app\s*=\s*FastAPI\([^)]*\)', src)

if app_def_match:
    # 3. Insert the correct handler RIGHT AFTER the app definition
    handler = '''

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})
'''
    insert_pos = app_def_match.end()
    src = src[:insert_pos] + handler + src[insert_pos:]
    MAIN.write_text(src, encoding="utf-8")
    print("✅ Fixed: Exception handler is now inserted BELOW the app definition.")
else:
    print("❌ Error: Could not find 'app = FastAPI(...)' in main.py")

print("\nNow you can start the server.")
