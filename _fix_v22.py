from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")
MAIN = ROOT / "main.py"

print("[1] Fixing the FFmpeg SyntaxError...")
src = MAIN.read_text(encoding="utf-8")

# Regex to find the broken video_generate function and replace it entirely
pattern = re.compile(r'@app\.post\("/api/video/generate"\)[\s\S]*?(?=# --- 4\. OTHER AGENTS ---|@app\.post|@app\.get)')

new_func = '''@app.post("/api/video/generate")
async def video_generate(payload: dict):
    try:
        storyboard = payload.get("storyboard", "")
        out_path = os.path.join("workspace_downloads", f"video_{uuid.uuid4().hex[:6]}.mp4")
        
        # Clean text for FFmpeg
        safe_text = storyboard.replace("'", "").replace('"', '').replace("\\n", " ")[:80]
        
        # Use a list instead of a string to avoid any quoting issues
        cmd = [
            "ffmpeg", "-f", "lavfi", "-i", "color=c=0x1e293b:s=1280x720:d=5",
            "-vf", f"drawtext=text='{safe_text}':fontcolor=white:fontsize=40:x=(w-text_w)/2:y=(h-text_h)/2",
            "-c:v", "libx264", "-t", "5", "-pix_fmt", "yuv420p", out_path, "-y"
        ]
        
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return {"status": "ok", "video_url": f"/downloads/{os.path.basename(out_path)}"}
    except Exception as e:
        return {"status": "error", "output": f"FFmpeg Error: {str(e)}. Ensure FFmpeg is installed and in PATH."}
'''

if pattern.search(src):
    src = pattern.sub(new_func, src)
    MAIN.write_text(src, encoding="utf-8")
    print("✅ Fixed! Replaced broken f-string with a safe list.")
else:
    print("⚠️ Could not find the video_generate function. It may have been named differently.")

print("\nDONE. Restart the server.")
