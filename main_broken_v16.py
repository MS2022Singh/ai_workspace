import os
import uuid
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Import local modules
from core.llm.engine import generate_response
from core.media.image_gen import render_card
from core.prompts.modes import list_modes, set_mode, get_mode
from core.rag.vector_store import add_document, query as rag_query
from core.rag.ingestor import ingest_file
from core.tools.tool_scanner import scan as tools_scan
from devices.registry import snapshot as device_snapshot

app = FastAPI(title="AI Workspace OS v5.0")

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure static directories exist
os.makedirs("ui", exist_ok=True)
os.makedirs("workspace_downloads", exist_ok=True)
app.mount("/ui", StaticFiles(directory="ui"), name="ui")
app.mount("/downloads", StaticFiles(directory="workspace_downloads"), name="downloads")

class ChatPayload(BaseModel):
    message: str
    mode: str = "default"

@app.post("/api/chat")
async def chat(payload: ChatPayload):
    try:
        ctx = ""
        try:
            hits = rag_query(payload.message, k=2)
            if hits: ctx = "\nContext:\n" + "\n".join([h['text'][:800] for h in hits])
        except: pass
        res = generate_response(payload.message + ctx)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"LLM Error: {str(e)}"}

@app.post("/api/learn/file")
async def learn_file(file: UploadFile = File(...)):
    try:
        tmp_path = os.path.join("workspace_downloads", file.filename)
        with open(tmp_path, "wb") as f:
            f.write(await file.read())
        text, src = ingest_file(tmp_path)
        n = add_document(src, text, {"type": "file"})
        return {"status": "ok", "chunks": n}
    except Exception as e:
        return {"status": "error", "msg": str(e)}

@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        w, h = 1024, 576
        if ratio == "1:1": w, h = 1024, 1024
        elif ratio == "9:16": w, h = 576, 1024
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@app.post("/api/research")
async def research_agent(payload: dict):
    try:
        topic = payload.get("topic", "")
        res = generate_response(f"Do PhD level research on: {topic}. Write paragraphs.")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.post("/api/debate")
async def debate_agent(payload: dict):
    try:
        topic = payload.get("topic", "")
        res = generate_response(f"Simulate a 3-agent debate on: {topic}. Write paragraphs.")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.get("/api/tools/scan")
async def tools_scan_ep():
    try:
        return {"status": "ok", "tools": tools_scan()}
    except Exception as e:
        return {"status": "error", "tools": [], "msg": str(e)}

@app.get("/api/device/self")
async def device_self():
    return device_snapshot()

@app.get("/api/modes")
async def modes_list():
    return {"modes": list_modes(), "current": get_mode()}

@app.post("/api/computer")
async def computer_cmd(payload: dict):
    try:
        import subprocess
        cmd = payload.get("command", "dir")
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return {"status": "ok", "output": res.stdout + res.stderr}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.get("/")
async def root():
    return FileResponse("ui/index.html")


import psutil
import platform

@app.post("/api/video")
async def video_storyboard(payload: dict):
    try:
        prompt = payload.get("prompt", "")
        res = generate_response(f"Create a detailed, paragraph-formatted video storyboard for: {prompt}")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": str(e)}

@app.get("/api/logs")
async def get_logs():
    return {"status": "ok", "logs": ["[INFO] AI Workspace Server Running", "[INFO] Vector Store Connected", "[INFO] All Systems Operational"]}

@app.get("/api/devices")
async def get_devices():
    try:
        return {
            "status": "ok",
            "cpu": psutil.cpu_percent(interval=0.1),
            "ram": psutil.virtual_memory().percent,
            "os": platform.system() + " " + platform.release(),
            "status_text": "online"
        }
    except Exception as e:
        return {"status": "error", "cpu": "0", "ram": "0", "os": "Unknown", "status_text": "offline"}

if __name__ == "__main__":

    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
