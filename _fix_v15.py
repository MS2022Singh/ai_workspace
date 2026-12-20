from pathlib import Path

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"

print("Patching root route to serve the UI...")
src = MAIN.read_text(encoding="utf-8")

# 1. Ensure FileResponse is imported
if "FileResponse" not in src:
    src = src.replace(
        "from fastapi.responses import JSONResponse",
        "from fastapi.responses import JSONResponse, FileResponse"
    )

# 2. Replace the JSON root route with a FileResponse serving the UI
old_root = '''@app.get("/")
async def root():
    return JSONResponse(content={"message": "AI Workspace API is running. Go to /ui/index.html"})'''

new_root = '''@app.get("/")
async def root():
    return FileResponse("ui/index.html")'''

if old_root in src:
    src = src.replace(old_root, new_root)
    MAIN.write_text(src, encoding="utf-8")
    print("✅ Fixed! The root route now serves ui/index.html.")
else:
    print("⚠️ Could not find the exact JSON root route. Please check main.py manually.")
