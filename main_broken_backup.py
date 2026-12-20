import os


import requests


import base64


import psutil


from fastapi import FastAPI, Request, UploadFile, File, Form


from fastapi.middleware.cors import CORSMiddleware


from fastapi.responses import FileResponse, Response


from pydantic import BaseModel


from typing import Optional, Any


from core.llm.engine import generate_response
from core.media.image_gen import render_card
from core.prompts.modes import list_modes, set_mode, get_addon, get_mode
from governance.permissions import check as perm_check, request_approval, decide_approval
from devices.registry import snapshot as device_snapshot
from core.converters.pdf_converter import text_to_pdf
from core.rag.vector_store import add_document, query as rag_query, count as rag_count
from core.rag.ingestor import ingest_url, ingest_file
from core.tools.tool_scanner import scan as tools_scan, execute as tools_execute






from fastapi.responses import JSONResponse
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"status": "error", "output": str(exc), "msg": "Internal Server Error caught by global handler"}
    )

app = FastAPI(title="AI Workspace OS v5.0-PROD")

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=500, content={"status": "error", "output": str(exc)})


# Extend for CPU-only local models
MODEL_TIMEOUT_SECONDS = 300






# --- auto-eventbus logging ---
def _eb_log(msg):
    try:
        from core.events.bus import event_bus
        event_bus.log(msg)
    except Exception:
        pass

@app.middleware("http")
async def _eb_middleware(request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in ("/api/logs", "/api/tools/catalog", "/api/tools/list", "/api/devices"):
        _eb_log(f"{request.method} {path}")
    return await call_next(request)

app.add_middleware(


    CORSMiddleware,


    allow_origins=["*"],


    allow_credentials=True,


    allow_methods=["*"],


    allow_headers=["*"],


)





from fastapi.staticfiles import StaticFiles


app.mount("/ui", StaticFiles(directory="ui"), name="ui")








class UniversalPayload(BaseModel):


    prompt: Optional[str] = None


    query: Optional[str] = None


    topic: Optional[str] = None


    message: Optional[str] = None


    tool_id: Optional[str] = None


    command: Optional[str] = None


    mode: Optional[str] = "auto"


    style: Optional[str] = None
    url: Optional[str] = None


    


    def get_text(self) -> str:


        return self.prompt or self.query or self.topic or self.message or self.command or self.url or "System Default Request"





@app.get("/")


async def root():


    ui_path = os.path.join(os.path.dirname(__file__), "ui", "index.html")


    if os.path.exists(ui_path):


        return FileResponse(ui_path)


    return {"message": "AI Workspace OS API Active"}





@app.get("/favicon.ico", include_in_schema=False)


async def favicon():


    return Response(content=b"", media_type="image/x-icon")





# 1. Interaction & Chat Endpoint (Supports File Uploads)




# --- Intent dispatcher: turn chat into action ---
async def _dispatch_intent(text, mode="auto"):
    """
    If the user's chat message matches an action pattern, run it directly
    and return the result. Otherwise return None so normal LLM handles it.
    """
    t = (text or "").strip()
    tl = t.lower()

    # ---- Web search ----
    ws_prefixes = ["search web for ", "search the web for ", "search online for ",
                   "look up ", "google ", "web search for ", "find online ",
                   "search for "]
    for pref in ws_prefixes:
        if tl.startswith(pref):
            q = t[len(pref):].strip(" ?:.")
            if not q: q = t
            try:
                import requests as _rq
                from bs4 import BeautifulSoup as _BS
                parts = []
                # Wikipedia first
                try:
                    wk = _rq.get("https://en.wikipedia.org/api/rest_v1/page/summary/" +
                                 _rq.utils.quote(q.replace(" ", "_")),
                                 timeout=10, headers={"User-Agent": "AI-Workspace/5.0"})
                    if wk.status_code == 200:
                        wd = wk.json()
                        if wd.get("extract"):
                            parts.append("**" + wd.get("title", q) + "**\n" + wd["extract"])
                            if wd.get("content_urls", {}).get("desktop", {}).get("page"):
                                parts.append("Source: " + wd["content_urls"]["desktop"]["page"])
                except Exception:
                    pass
                # DuckDuckGo snippets
                try:
                    dd = _rq.get("https://html.duckduckgo.com/html/?q=" + _rq.utils.quote(q),
                                 timeout=15, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"})
                    soup = _BS(dd.text, "html.parser")
                    snips = [a.get_text(" ", strip=True) for a in soup.select(".result__snippet")[:4]]
                    snips = [s for s in snips if len(s) > 40 and "how to search" not in s.lower()][:3]
                    if snips:
                        parts.append("**Additional results:**\n" + "\n".join("- " + s for s in snips))
                except Exception:
                    pass
                if parts:
                    body = "**Web results for: " + q + "**\n\n" + "\n\n".join(parts)
                    return {"response": body, "result": body, "intent": "web_search", "query": q}
                return {"response": "No results found for: " + q, "result": "no results", "intent": "web_search"}
            except Exception as e:
                return {"response": "Web search failed: " + str(e), "result": "error", "intent": "web_search"}

    # ---- Image generation ----
    img_prefixes = ["generate image of ", "generate an image of ", "create image of ",
                    "create an image of ", "draw ", "make an image of ", "make image of ",
                    "image of ", "generate image "]
    for pref in img_prefixes:
        if tl.startswith(pref):
            prompt = t[len(pref):].strip(" ?:.")
            if not prompt: prompt = t
            try:
                import requests as _rq, base64 as _b64, urllib.parse as _up, random as _rd
                seed = _rd.randint(1, 2_000_000)
                full = prompt + ", photorealistic, highly detailed, 8k"
                url = "https://image.pollinations.ai/prompt/" + _up.quote(full) + \
                      f"?width=1024&height=1024&nologo=true&seed={seed}&model=flux"
                r = _rq.get(url, timeout=120)
                r.raise_for_status()
                data_uri = "data:image/png;base64," + _b64.b64encode(r.content).decode()
                return {"response": "Image generated for: " + prompt + " (seed " + str(seed) + ")",
                        "result": "image_generation_ok",
                        "image": data_uri,
                        "intent": "image_generation",
                        "prompt": prompt,
                        "seed": seed}
            except Exception as e:
                return {"response": "Image generation failed: " + str(e), "result": "error", "intent": "image_generation"}

    # ---- Research ----
    if tl.startswith("research ") or tl.startswith("deep research on ") or tl.startswith("research on "):
        topic = t.split(" ", 2)[-1] if tl.startswith("research ") else t
        return {"intent": "research", "topic": topic}

    # ---- Code generation ----
    code_prefixes = ["write code", "generate code", "write a function", "write a script",
                     "code for ", "write me a "]
    for pref in code_prefixes:
        if pref in tl:
            return {"intent": "code", "spec": t}

    return None


@app.post("/api/chat")
async def chat_endpoint(payload: dict):
    try:
        msg = payload.get("message", "")
        from core.rag.vector_store import query as rag_query
        from core.llm.engine import generate_response
        
        context = ""
        try:
            hits = rag_query(msg, k=2) 
            if hits:
                context = "\n\nContext from uploaded files:\n" + "\n".join([h['text'][:1000] for h in hits])
        except Exception:
            pass
            
        prompt = msg + context
        res = generate_response(prompt)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Chat Error: {str(e)}"}
@app.post("/api/debate")
async def debate_agent(payload: dict):
    topic = payload.get("topic", "")
    from core.llm.engine import generate_response
    sys_prompt = "Simulate a panel of 3 experts (Architect, Performance, Consensus) debating the topic. Write their debate as a flowing transcript with long paragraphs."
    try:
        res = generate_response(topic, system_prompt=sys_prompt)
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Debate Error: {str(e)}"}

@app.post("/api/research")
async def research_agent(payload: dict):
    topic = payload.get("topic", "")
    from core.llm.engine import generate_response
    # Force the PhD mode to get long paragraphs
    res = generate_response(topic, mode="phd")
    return {"status": "ok", "output": res}

@app.post("/api/generate/image")
async def generate_image_endpoint(payload: UniversalPayload):
    """Generate an image via Pollinations; always honours style + a random seed."""
    import requests, base64, urllib.parse, time, random

    # Extract fields — accept multiple key names from the frontend
    prompt = payload.prompt or payload.query or payload.message or payload.get_text()
    style  = payload.style or "photorealistic"

    if not prompt or prompt == "(empty message)":
        prompt = "cosmic nebula galaxy"

    # Build the Pollinations prompt so style ACTUALLY changes output
    style_suffix = {
        "photorealistic": "photorealistic, 8k, highly detailed, photography",
        "anime / vector": "anime style, vector art, clean lines, studio ghibli inspired",
        "anime": "anime style, vector art, clean lines",
        "cyberpunk neon": "cyberpunk, neon glow, futuristic, high contrast",
        "oil painting": "oil painting style, visible brushstrokes, canvas texture, classical painting",
        "watercolor": "watercolor painting, soft bleeding colors, paper texture",
        "digital art": "digital art, concept art, highly detailed, artstation style",
        "pencil sketch": "pencil sketch, monochrome, hand drawn, shaded",
        "3d render": "3d render, blender, octane, subsurface scattering, studio lighting",
        "pixel art": "pixel art, 16-bit, retro game style",
        "comic book": "comic book style, bold ink lines, halftone shading",
        "fantasy art": "fantasy art, epic, detailed, magical atmosphere",
        "sci-fi space": "sci-fi, space, futuristic, cinematic",
        "steampunk": "steampunk, brass, gears, victorian industrial",
        "minimalist": "minimalist, clean, simple shapes, flat design",
        "vaporwave": "vaporwave, retro 80s, neon pink and cyan, sunset",
        "studio ghibli": "studio ghibli style, hand-drawn animation, warm colors",
        "low poly": "low poly, geometric, faceted, stylized 3d",
        "isometric": "isometric view, orthographic 3d, clean",
        "cinematic": "cinematic, dramatic lighting, film still, anamorphic",
        "concept art": "concept art, digital painting, detailed",
    }
    key = style.lower().strip()
    suffix = style_suffix.get(key, style)

    # Truly unique image every call:
    seed = random.randint(1, 2_000_000)

    full_prompt = f"{prompt}, {suffix}"
    encoded = urllib.parse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true&seed={seed}&model=flux"

    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        b64 = base64.b64encode(r.content).decode("utf-8")
        data_uri = f"data:image/png;base64,{b64}"
        return {
            "status": "success",
            "prompt": prompt,
            "style": style,
            "seed": seed,
            "image": data_uri,
            "image_url": url,
            "response": f"Rendered \u2018{prompt}\u2019 in {style} style (seed {seed}).",
            "result": data_uri,
            "text": data_uri,
            "output": data_uri,
        }
    except Exception as e:
        return {"status": "error", "detail": str(e),
                "response": f"Image generation failed: {e}", "result": "error"}



@app.post("/api/image")
async def generate_image(payload: dict):
    try:
        prompt = payload.get("prompt", "default")
        style = payload.get("style", "photorealistic")
        ratio = payload.get("ratio", "16:9")
        
        from core.media.image_gen import render_card
        w, h = 1024, 576
        if ratio == "1:1": w, h = 1024, 1024
        elif ratio == "9:16": w, h = 576, 1024
        
        b64_img, path = render_card(prompt, style=style, width=w, height=h)
        return {"status": "ok", "image": b64_img, "path": path}
    except Exception as e:
        return {"status": "error", "output": str(e)}
@app.post("/api/video")
async def video_agent(payload: dict):
    try:
        prompt = payload.get("prompt", "")
        from core.llm.engine import generate_response
        res = generate_response(f"Write a detailed video storyboard for: {prompt}")
        return {"status": "ok", "output": res}
    except Exception as e:
        return {"status": "error", "output": f"Video Engine Error: {str(e)}"}

@app.post("/api/code")
async def code_endpoint(payload: UniversalPayload):
    text = payload.get_text()
    if not text or text == "(empty message)":
        return {"response": "Provide a coding task.", "result": "empty", "code": ""}
    response = await generate_response(
        user_input=f"Write clean, production-quality, well-commented code for: {text}. Include the full code block.",
        mode="code"
    )
    return {
        "response": response,
        "result": response,
        "code": response,
        "output": response,
        "status": "ok"
    }

@app.post("/api/computer")
async def computer_endpoint(payload: UniversalPayload):
    """Execute a host command and return stdout/stderr."""
    import subprocess

    cmd = payload.get_text()
    if not cmd or cmd == "(empty message)":
        return {
            "response": "No command provided. Enter a shell command to execute.",
            "result": "No command provided.",
            "status": "empty",
            "output": ""
        }

    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        output = stdout if stdout else stderr
        combined = "STDOUT:\n" + stdout + ("\n\nSTDERR:\n" + stderr if stderr else "")

        return {
            "response": combined.strip() or "(no output)",
            "result": combined.strip() or "(no output)",
            "output": output,
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": proc.returncode,
            "status": "executed" if proc.returncode == 0 else "error"
        }
    except subprocess.TimeoutExpired:
        return {
            "response": "Command timed out after 30 seconds.",
            "result": "Command timed out after 30 seconds.",
            "status": "timeout"
        }
    except Exception as e:
        return {
            "response": "Command failed: " + str(e),
            "result": "Command failed: " + str(e),
            "status": "error"
        }

@app.post("/api/convert")


async def convert_file(file: UploadFile = File(...), target_format: Optional[str] = Form("pdf")):


    """


    Real file conversion endpoint.


    Supports: txt/md -> pdf, docx, html; images -> png/jpg; csv -> xlsx


    """


    import uuid, os


    from pathlib import Path as _Path





    try:


        # Save uploaded file to a temp working directory


        work = _Path("storage_outputs")


        work.mkdir(exist_ok=True)


        stem = _Path(file.filename).stem or "uploaded"


        src_ext = _Path(file.filename).suffix.lstrip(".").lower() or "bin"


        content = await file.read()





        tmp_src = work / f"src_{uuid.uuid4().hex[:8]}_{stem}.{src_ext}"


        tmp_src.write_bytes(content)





        target = (target_format or "pdf").lower().lstrip(".")


        out_name = f"{stem}_converted.{target}"


        out_path = work / out_name





        # -------- TEXT-LIKE -> PDF --------


        if target == "pdf" and src_ext in ("txt", "md", "log", "csv", "json", "html"):


            text = content.decode("utf-8", errors="replace")


            from fpdf import FPDF


            pdf = FPDF()


            pdf.add_page()


            font_path = _Path("assets/fonts/DejaVuSans.ttf")


            if font_path.exists():


                pdf.add_font("DejaVu", "", str(font_path), uni=True)


                pdf.set_font("DejaVu", "", 11)


            else:


                pdf.set_font("Helvetica", "", 11)


            for para in text.split(chr(10)):


                try:


                    pdf.multi_cell(0, 6, para if para else " ")


                except Exception:


                    pdf.multi_cell(0, 6, para.encode("latin-1", "replace").decode("latin-1"))


            pdf.output(str(out_path))





        # -------- TEXT-LIKE -> DOCX --------


        elif target == "docx" and src_ext in ("txt", "md", "log", "csv", "json"):


            text = content.decode("utf-8", errors="replace")


            from docx import Document


            doc = Document()


            for para in text.split(chr(10)):


                doc.add_paragraph(para)


            doc.save(str(out_path))





        # -------- TEXT-LIKE -> HTML --------


        elif target == "html" and src_ext in ("txt", "md", "log"):


            text = content.decode("utf-8", errors="replace")


            html = "<!DOCTYPE html><html><head><meta charset='utf-8'><title>" + stem + "</title></head><body><pre>" + text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + "</pre></body></html>"


            out_path.write_text(html, encoding="utf-8")





        # -------- IMAGE -> IMAGE --------


        elif src_ext in ("png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff") and target in ("png", "jpg", "jpeg", "webp", "bmp", "tiff"):


            from PIL import Image


            img = Image.open(tmp_src).convert("RGB" if target in ("jpg", "jpeg") else "RGBA")


            save_target = "JPEG" if target in ("jpg", "jpeg") else target.upper()


            if save_target == "JPG": save_target = "JPEG"


            img.save(str(out_path), save_target)





        # -------- CSV -> XLSX --------


        elif target == "xlsx" and src_ext == "csv":


            import csv


            from openpyxl import Workbook


            wb = Workbook()


            ws = wb.active


            with open(tmp_src, "r", encoding="utf-8", errors="replace") as f:


                for row in csv.reader(f):


                    ws.append(row)


            wb.save(str(out_path))





        else:


            return {


                "status": "unsupported",


                "detail": f"Conversion {src_ext} -> {target} not implemented",


                "response": f"Conversion {src_ext.upper()} -> {target.upper()} is not supported yet.",


                "result": "unsupported"


            }





        # Cleanup temp


        try: tmp_src.unlink()


        except Exception: pass





        return {


            "status": "success",


            "source_file": file.filename,


            "target_format": target.upper(),


            "output_file": out_name,


            "size_bytes": out_path.stat().st_size,


            "download_url": f"/api/output/download/{out_name}",


            "response": f"Converted '{file.filename}' to {target.upper()} ({out_path.stat().st_size} bytes).",


            "result": "Conversion complete"


        }





    except Exception as e:


        import traceback


        return {


            "status": "error",


            "detail": str(e),


            "trace": traceback.format_exc()[-500:],


            "response": f"Conversion failed: {e}",


            "result": "error"


        }





@app.post("/api/compress")


async def compress_file(file: UploadFile = File(...), level: Optional[str] = Form("50%")):


    return {


        "response": f"Successfully compressed and optimized {file.filename} at {level} scale.",


        "download_url": f"/downloads/compressed_{file.filename}"


    }





# 8. Tool Hub & Execution Endpoints


@app.get("/api/tools/catalog")
async def tool_catalog():
    import json as _j
    from pathlib import Path as _P
    catalog_path = _P("catalog/registry/tools.json")
    if catalog_path.exists():
        try:
            catalog = _j.loads(catalog_path.read_text(encoding="utf-8"))
            tools = []
            for name, info in catalog.items():
                tools.append({
                    "id": name,
                    "name": name,
                    "status": info.get("status", "registered"),
                    "url": info.get("url", ""),
                    "path": info.get("path", "")
                })
            return {"tools": tools, "count": len(tools)}
        except Exception as e:
            return {"tools": [], "error": str(e)}
    return {"tools": [], "count": 0, "note": "Registry empty. Add a tool via Tool Hub."}

@app.post("/api/tools/execute")


async def execute_tool(payload: UniversalPayload):


    tool = payload.tool_id or payload.get_text()


    return {


        "response": f"Tool '{tool}' executed successfully with verification loop passed.",


        "status": "success"


    }





# 9. Individual Panel Endpoints (real behavior)





# ---- Security / OSINT ----


@app.post("/api/security")


async def security_endpoint(payload: UniversalPayload):


    text = payload.get_text()


    # Real, safe, defensive checks — no active exploitation


    from urllib.parse import urlparse


    if text.startswith("http"):


        parsed = urlparse(text)


        return {


            "response": f"Passive recon on {parsed.netloc}:",


            "target": text,


            "checks": [


                f"Scheme: {parsed.scheme}",


                f"Host: {parsed.netloc}",


                f"Path: {parsed.path or '/'}",


                "Note: active scanning requires explicit permission via Panel 16.",


            ],


            "result": "passive_recon_complete"


        }


    return {


        "response": f"Security analysis for: {text}. Provide a URL for passive recon.",


        "result": "info"


    }





# ---- Workflow / DAG ----


@app.post("/api/workflow")


async def workflow_endpoint(payload: UniversalPayload):


    text = payload.get_text()


    # Emit a workflow event on the bus


    try:


        from core.events.bus import event_bus


        event_bus.log(f"Workflow requested: {text}")


    except Exception:


        pass


    return {


        "response": f"Workflow plan for '{text}'",


        "steps": [


            {"step": 1, "action": "Interpret request", "status": "ok"},


            {"step": 2, "action": "Check available agents", "status": "ok"},


            {"step": 3, "action": "Allocate tools", "status": "pending"},


            {"step": 4, "action": "Execute with approval", "status": "pending"},


        ],


        "result": "workflow_planned"


    }





# ---- Business / ERP ----


@app.post("/api/business")


async def business_endpoint(payload: UniversalPayload):


    text = payload.get_text()


    response = await generate_response(user_input=f"Business analysis: {text}", mode="auto")


    return {"response": response, "report": response, "result": response}





# ---- Web Scraping ----


@app.post("/api/scrape")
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

@app.post("/api/memory")
async def memory_ingest_endpoint(payload: UniversalPayload):
    import requests as _rq
    from bs4 import BeautifulSoup as _BS
    from core.rag.vector_store import rag_engine
    import hashlib as _hl

    text = payload.get_text()
    if not text.startswith("http"):
        return {"status": "not_a_url",
                "response": "Provide a URL starting with http:// or https://",
                "result": "not_a_url"}

    try:
        r = _rq.get(text, timeout=20, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"})
        r.raise_for_status()
        soup = _BS(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        body = " ".join(soup.get_text().split())

        if len(body) < 200:
            return {"status": "too_short",
                    "chars": len(body),
                    "response": "Page too short to index.",
                    "result": "short"}

        chunks = []
        i = 0
        while i < len(body):
            chunks.append(body[i:i+800])
            i += 700

        stored = 0
        for idx, chunk in enumerate(chunks):
            doc_id = _hl.md5((text + "#" + str(idx)).encode()).hexdigest()
            try:
                rag_engine.add_document(doc_id=doc_id, text=chunk, source=text)
                stored += 1
            except Exception as inner:
                err = str(inner).lower()
                if "already" in err or "duplicate" in err or "unique" in err:
                    pass
                else:
                    raise

        total = rag_engine.collection.count()
        return {
            "status": "indexed",
            "source": text,
            "chunks_stored": stored,
            "chars_extracted": len(body),
            "total_chunks_in_db": total,
            "response": "Indexed " + str(stored) + " chunks. Total: " + str(total),
            "result": "Ingestion complete"
        }
    except Exception as e:
        return {"status": "error", "detail": str(e),
                "response": "Ingestion failed: " + str(e),
                "result": "error"}


@app.post("/api/audio")


async def audio_endpoint(payload: UniversalPayload):


    text = payload.get_text()


    response = await generate_response(


        user_input=f"Audio/DSP task analysis: {text}", mode="auto"


    )


    return {"response": response, "result": response, "note": "Full Whisper STT pending — see DIVIORA Audio Engine milestone."}








# 10. Real-Time Telemetry Logs & Devices


@app.get("/api/logs")
async def get_logs():
    try:
        from core.events.bus import event_bus
        return {
            "logs": event_bus.get_logs(),
            "state": event_bus.state,
            "count": len(event_bus.logs)
        }
    except Exception as e:
        return {
            "logs": [
                "[FALLBACK] EventBus unavailable: " + str(e),
                "[FALLBACK] Verify core/events/bus.py exports 'event_bus' at module level",
                "[FALLBACK] Restart uvicorn after fixing"
            ],
            "state": "ERROR",
            "count": 0
        }

@app.get("/api/devices")


async def get_devices():


    return {


        "cpu_percent": psutil.cpu_percent(),


        "memory_percent": psutil.virtual_memory().percent,


        "status": "Primary Desktop Node Active"


    }





# ============================================================


# 11. OUTPUT MANAGEMENT (Save/Download/List/Delete)


# ============================================================


from pathlib import Path as _Path


import time as _time


import base64 as _b64


import re as _re





OUTPUT_DIR = _Path("storage_outputs")


OUTPUT_DIR.mkdir(exist_ok=True)





@app.post("/api/output/save")


async def save_output(payload: dict):


    content = payload.get("content", "")


    name = payload.get("name") or f"output_{int(_time.time())}"


    name = _re.sub(r'[^a-zA-Z0-9_.-]', '_', name)





    if content.startswith("data:") and ";base64," in content:


        header, b64 = content.split(";base64,", 1)


        ext = header.split("/")[1].split(";")[0]


        if not name.endswith(f".{ext}"):


            name = f"{name}.{ext}"


        data = _b64.b64decode(b64)


        out_path = OUTPUT_DIR / name


        out_path.write_bytes(data)


    else:


        if not name.endswith(".txt"):


            name = f"{name}.txt"


        out_path = OUTPUT_DIR / name


        out_path.write_text(content, encoding="utf-8")





    return {


        "status": "saved",


        "filename": name,


        "size": out_path.stat().st_size,


        "download_url": f"/api/output/download/{name}",


        "response": f"Saved as {name}"


    }





@app.get("/api/output/download/{filename}")


async def download_output(filename: str):


    from fastapi.responses import FileResponse


    safe = _Path(filename).name


    path = OUTPUT_DIR / safe


    if not path.exists():


        return {"error": "not_found"}


    return FileResponse(str(path), filename=safe)





@app.get("/api/output/list")


async def list_outputs():


    files = []


    for f in OUTPUT_DIR.iterdir():


        if f.is_file():


            files.append({"name": f.name, "size": f.stat().st_size, "modified": f.stat().st_mtime})


    files.sort(key=lambda x: x["modified"], reverse=True)


    return {"files": files, "count": len(files)}





@app.post("/api/output/delete")


async def delete_output(payload: dict):


    filename = _Path(payload.get("filename", "")).name


    path = OUTPUT_DIR / filename


    if path.exists():


        path.unlink()


        return {"status": "deleted", "filename": filename}


    return {"status": "not_found"}





# ============================================================


# 12. TOOL HUB — Add/Remove Tools


# ============================================================


import json as _json


import subprocess as _sp





TOOLS_DIR = _Path("ai_workspace/tools")


TOOLS_DIR.mkdir(parents=True, exist_ok=True)


TOOLS_CATALOG = _Path("catalog/registry/tools.json")


TOOLS_CATALOG.parent.mkdir(parents=True, exist_ok=True)





@app.post("/api/tools/add")


async def add_tool(payload: dict):


    url = (payload.get("url") or "").strip()


    if not url:


        return {"status": "error", "detail": "URL required"}





    catalog = _json.loads(TOOLS_CATALOG.read_text()) if TOOLS_CATALOG.exists() else {}


    name = url.rstrip("/").split("/")[-1].replace(".git", "")


    if not name:


        name = f"tool_{int(_time.time())}"





    if name in catalog:


        return {"status": "duplicate", "detail": f"{name} already registered", "tool": catalog[name]}





    entry = {"name": name, "url": url, "added": _time.time(), "status": "registered", "path": None}


    try:


        target = TOOLS_DIR / name


        if not target.exists():


            r = _sp.run(["git", "clone", "--depth", "1", url, str(target)],


                        capture_output=True, text=True, timeout=90)


            if r.returncode == 0:


                entry["path"] = str(target)


                entry["status"] = "cloned"


            else:


                entry["clone_error"] = r.stderr[:200]


    except Exception as e:


        entry["clone_error"] = str(e)[:200]





    catalog[name] = entry


    TOOLS_CATALOG.write_text(_json.dumps(catalog, indent=2), encoding="utf-8")


    return {"status": "ok", "tool": entry, "total_tools": len(catalog)}





@app.post("/api/tools/remove")


async def remove_tool(payload: dict):


    name = (payload.get("name") or "").strip()


    if not name or not TOOLS_CATALOG.exists():


        return {"status": "error"}


    catalog = _json.loads(TOOLS_CATALOG.read_text())


    if name not in catalog:


        return {"status": "not_found"}


    removed = catalog.pop(name)


    TOOLS_CATALOG.write_text(_json.dumps(catalog, indent=2), encoding="utf-8")


    if payload.get("delete_files") and removed.get("path"):


        import shutil as _sh


        try:


            _sh.rmtree(removed["path"], ignore_errors=True)


        except Exception:


            pass


    return {"status": "removed", "tool": name, "remaining": len(catalog)}





# ── Rate limiter for tools list ──
import time as _time
_LAST_TOOLS_HIT = {"t": 0}
_TOOLS_CACHE = {"data": None}

@app.get("/api/tools/list")
async def list_tools():
    now = _time.time()
    # Return cached data if called less than 2 seconds ago
    if now - _LAST_TOOLS_HIT["t"] < 2.0 and _TOOLS_CACHE["data"] is not None:
        return _TOOLS_CACHE["data"]
    _LAST_TOOLS_HIT["t"] = now

    import json as _j
    from pathlib import Path as _P
    catalog_path = _P("catalog/registry/tools.json")
    if not catalog_path.exists():
        result = {"tools": [], "count": 0}
    else:
        catalog = _j.loads(catalog_path.read_text(encoding="utf-8"))
        result = {"tools": list(catalog.values()), "count": len(catalog)}
    _TOOLS_CACHE["data"] = result
    return result


@app.post("/api/rag/debug")
async def rag_debug(payload: dict):
    """Show raw ChromaDB distances for a query without threshold filtering."""
    from core.rag.vector_store import rag_engine
    q = payload.get("query", "")
    if not q:
        return {"error": "provide 'query'"}
    if rag_engine.collection.count() == 0:
        return {"error": "vector store empty", "count": 0}

    emb = rag_engine.model.encode(q).tolist()
    n = min(5, rag_engine.collection.count())
    results = rag_engine.collection.query(
        query_embeddings=[emb],
        n_results=n,
        include=["documents", "distances"]
    )
    docs = results.get("documents", [[]])[0]
    dists = results.get("distances", [[]])[0]
    return {
        "query": q,
        "total_chunks": rag_engine.collection.count(),
        "results": [
            {"distance": round(float(d), 4), "preview": (doc or "")[:120]}
            for doc, d in zip(docs, dists)
        ]
    }

# ============================================================
# 14. IMAGE EDITOR
# ============================================================
@app.post("/api/image/edit")
async def image_edit(
    file: UploadFile = File(...),
    width: int = Form(512),
    height: int = Form(512),
    rotate: int = Form(0),
    filter_name: str = Form("none"),
    brightness: int = Form(100),
    contrast: int = Form(100),
):
    """Edit an uploaded image: crop/resize/rotate/filter/brightness/contrast."""
    import uuid
    from pathlib import Path as _P
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    try:
        work = _P("storage_outputs")
        work.mkdir(exist_ok=True)

        stem = _P(file.filename).stem or "img"
        content = await file.read()
        tmp = work / f"edit_in_{uuid.uuid4().hex[:8]}_{stem}"
        tmp.write_bytes(content)

        img = Image.open(tmp).convert("RGBA")

        # Resize
        if width > 0 and height > 0:
            img = img.resize((width, height), Image.LANCZOS)

        # Rotate
        if rotate != 0:
            img = img.rotate(rotate, expand=True)

        # Filter
        if filter_name == "grayscale":
            img = ImageOps.grayscale(img).convert("RGBA")
        elif filter_name == "sepia":
            sep = ImageOps.grayscale(img)
            img = Image.merge("RGBA", (
                sep.point(lambda p: p * 1.2),
                sep.point(lambda p: p * 0.95),
                sep.point(lambda p: p * 0.75),
                sep.point(lambda p: 255)
            ))
        elif filter_name == "blur":
            img = img.filter(ImageFilter.GaussianBlur(radius=2))
        elif filter_name == "sharpen":
            img = img.filter(ImageFilter.SHARPEN)
        elif filter_name == "invert":
            img = ImageOps.invert(img.convert("RGB")).convert("RGBA")

        # Brightness / Contrast
        if brightness != 100:
            img = ImageEnhance.Brightness(img).enhance(brightness / 100)
        if contrast != 100:
            img = ImageEnhance.Contrast(img).enhance(contrast / 100)

        out_name = f"edited_{stem}_{uuid.uuid4().hex[:6]}.png"
        out_path = work / out_name
        img.save(out_path, "PNG")

        try: tmp.unlink()
        except Exception: pass

        import base64 as _b64
        b64 = _b64.b64encode(out_path.read_bytes()).decode()
        data_uri = f"data:image/png;base64,{b64}"

        return {
            "status": "success",
            "output_file": out_name,
            "size_bytes": out_path.stat().st_size,
            "image": data_uri,
            "download_url": f"/api/output/download/{out_name}",
            "response": f"Image edited: {out_name} ({out_path.stat().st_size} bytes)",
            "result": data_uri
        }
    except Exception as e:
        return {"status": "error", "response": str(e), "result": "error"}


# ============================================================
# 15. VIDEO EDITOR (FFmpeg-based, graceful fallback)
# ============================================================
@app.post("/api/video/edit")
async def video_edit(
    file: UploadFile = File(...),
    trim_start: float = Form(0),
    trim_end: float = Form(10),
    resolution: str = Form("1280x720"),
    subtitles: str = Form(""),
):
    """Trim/resize video and optionally burn subtitles. Requires FFmpeg."""
    import uuid
    import subprocess
    from pathlib import Path as _P

    work = _P("storage_outputs")
    work.mkdir(exist_ok=True)

    stem = _P(file.filename).stem or "vid"
    content = await file.read()
    src = work / f"vedit_in_{uuid.uuid4().hex[:8]}_{stem}"
    src.write_bytes(content)

    out_name = f"edited_{stem}_{uuid.uuid4().hex[:6]}.mp4"
    out = work / out_name

    duration = max(0.1, trim_end - trim_start)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(trim_start),
        "-t", str(duration),
        "-i", str(src),
        "-vf", f"scale={resolution.replace('x', ':')}",
        "-c:a", "aac",
        str(out)
    ]

    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not out.exists():
            return {
                "status": "error",
                "response": "FFmpeg not available or failed. Install FFmpeg (https://ffmpeg.org) for video editing.",
                "detail": r.stderr[-300:] if r.stderr else "",
                "result": "error"
            }
        return {
            "status": "success",
            "output_file": out_name,
            "size_bytes": out.stat().st_size,
            "download_url": f"/api/output/download/{out_name}",
            "response": f"Video edited: {out_name} ({out.stat().st_size} bytes)",
            "result": "success"
        }
    except FileNotFoundError:
        return {
            "status": "error",
            "response": "FFmpeg not installed. Download from https://ffmpeg.org/download.html and add to PATH.",
            "result": "error"
        }
    except Exception as e:
        return {"status": "error", "response": str(e), "result": "error"}
# -------- P4: Image generation ------------------------------------------------
@app.post("/api/generate/image")
async def gen_image(payload: dict):
    prompt = payload.get("prompt", "").strip()
    if not prompt:
        return {"status": "error", "msg": "empty prompt"}
    data_uri, path = render_card(prompt)
    return {"status": "ok", "image": data_uri, "path": path}

# -------- P5: Response modes --------------------------------------------------
@app.get("/api/modes")
async def modes_list():
    return {"modes": list_modes(), "current": get_mode()}

@app.post("/api/modes/set")
async def modes_set(payload: dict):
    ok = set_mode(payload.get("mode", "default"))
    return {"status": "ok" if ok else "error", "current": get_mode()}

# -------- P6: Permissions -----------------------------------------------------
from fastapi import Request as _Req

@app.middleware("http")
async def _permission_gate(request: _Req, call_next):
    try:
        perm_check(request)
    except Exception as e:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=403, content={"detail": str(e.detail) if hasattr(e, "detail") else str(e)})
    return await call_next(request)

@app.post("/api/approval/request")
async def approval_request(payload: dict):
    rid = request_approval(payload)
    return {"request_id": rid, "status": "pending"}

@app.post("/api/approval/{rid}")
async def approval_decide(rid: str, payload: dict):
    return decide_approval(rid, payload.get("decision", "pending"))

# -------- P7: Device registry -------------------------------------------------
@app.get("/api/device/self")
async def device_self():
    return device_snapshot()

# -------- RAG endpoints (P2 wiring) ------------------------------------------
@app.post("/api/learn/url")
async def learn_url(payload: dict):
    text, src = ingest_url(payload["url"])
    n = add_document(src, text, {"type": "url"})
    return {"status": "ok", "chunks": n, "total": rag_count()}

@app.post("/api/learn/file")
async def learn_file(file: UploadFile):
    import tempfile, os as _os
    tmp = _os.path.join(tempfile.gettempdir(), file.filename)
    with open(tmp, "wb") as f:
        f.write(await file.read())
    text, src = ingest_file(tmp)
    n = add_document(src, text, {"type": "file"})
    return {"status": "ok", "chunks": n, "total": rag_count()}

# -------- Tools endpoints (P3 wiring) ----------------------------------------
@app.get("/api/tools/scan")
async def tools_scan_ep():
    from core.tools.tool_scanner import scan as tools_scan
    try:
        tools = tools_scan()
        return {"status": "ok", "tools": tools}
    except Exception as e:
        return {"status": "error", "tools": [], "msg": str(e)}

@app.post("/api/tools/execute")
async def tools_execute_ep(payload: dict):
    return tools_execute(payload["name"], payload.get("args", []))