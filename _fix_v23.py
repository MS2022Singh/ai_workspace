from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"

print("[1] Fixing FFmpeg SyntaxError (escaping issue)...")
src = MAIN.read_text(encoding="utf-8")

# Find the broken video_generate function
pattern = re.compile(r'@app\.post\("/api/video/generate"\)[\s\S]*?(?=# --- 4\. OTHER AGENTS ---|@app\.post|@app\.get)')

new_func = '''@app.post("/api/video/generate")
async def video_generate(payload: dict):
    try:
        import subprocess
        import os
        import uuid
        import re
        
        storyboard = payload.get("storyboard", "")
        # Sanitize text: keep only alphanumeric, spaces, and basic punctuation. No newlines or quotes.
        safe_text = re.sub(r'[^a-zA-Z0-9 ,.!?-]', '', storyboard)[:80]
        if not safe_text:
            safe_text = "AI Video Generation"
            
        out_name = f"video_{uuid.uuid4().hex[:6]}.mp4"
        out_path = os.path.join("workspace_downloads", out_name)
        
        # FFmpeg command using a list to avoid all shell quoting issues
        cmd = [
            "ffmpeg", "-f", "lavfi", "-i", "color=c=0x1e293b:s=1280x720:d=5",
            "-vf", f"drawtext=text='{safe_text}':fontcolor=white:fontsize=40:x=(w-text_w)/2:y=(h-text_h)/2",
            "-c:v", "libx264", "-t", "5", "-pix_fmt", "yuv420p", out_path, "-y"
        ]
        
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return {"status": "ok", "video_url": f"/downloads/{out_name}"}
    except Exception as e:
        return {"status": "error", "output": f"FFmpeg Error: {str(e)}"}
'''

# Use lambda to avoid backslash escaping issues in the replacement string
if pattern.search(src):
    src = pattern.sub(lambda m: new_func, src)
    MAIN.write_text(src, encoding="utf-8")
    print("✅ Fixed! Replaced broken video_generate function.")
else:
    print("⚠️ Could not find the video_generate function.")
