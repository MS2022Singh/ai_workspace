import re
from pathlib import Path

p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Match the entire /api/chat endpoint
pattern = re.compile(
    r'@app\.post\("/api/chat"\)[\s\S]*?(?=\n@app\.)',
    re.MULTILINE
)

new_chat = '''@app.post("/api/chat")
async def chat_endpoint(request: Request):
    """Chat endpoint — accepts BOTH JSON and multipart/form-data."""
    message = None
    mode = "auto"
    file = None

    content_type = request.headers.get("content-type", "").lower()

    if "application/json" in content_type:
        try:
            data = await request.json()
        except Exception:
            data = {}
        message = data.get("message") or data.get("prompt") or data.get("query") or data.get("topic")
        mode = data.get("mode", "auto")
    else:
        try:
            form = await request.form()
            message = form.get("message")
            mode = form.get("mode", "auto")
            file = form.get("file")
        except Exception:
            pass

    # If still empty, try raw body as plain text
    if not message:
        try:
            raw = await request.body()
            if raw:
                message = raw.decode("utf-8", errors="ignore")[:4000]
        except Exception:
            pass

    text = (message or "").strip()

    # Diagnostic log so we can see what arrived
    print(f"[CHAT] mode={mode!r} message_len={len(text)} preview={text[:80]!r}")

    if not text or text == "(empty message)":
        return {
            "response": "I didn't receive a message. Please type a question and press Execute.",
            "result": "empty_input",
            "mode_used": mode,
            "rag_context_used": False
        }

    # RAG retrieval
    rag_context = ""
    try:
        from core.rag.vector_store import rag_engine
        rag_context = rag_engine.query_context(text, n_results=4)
    except Exception as e:
        print(f"[RAG WARN] {e}")

    actual_response = await generate_response(user_input=text, mode=mode, context=rag_context)
    return {
        "response": actual_response,
        "result": actual_response,
        "mode_used": mode,
        "rag_context_used": bool(rag_context),
        "context_chars": len(rag_context)
    }
'''

new_src, n = pattern.subn(lambda m: new_chat, src, count=1)
if n > 0:
    # Ensure Request is imported
    if "from fastapi import" in new_src and "Request" not in new_src.split("from fastapi import")[1].split("\n")[0]:
        new_src = new_src.replace(
            "from fastapi import FastAPI",
            "from fastapi import FastAPI, Request"
        )
        if "Request" not in new_src[:2000]:
            # Add to first fastapi import line
            lines = new_src.split("\n")
            for i, line in enumerate(lines):
                if line.startswith("from fastapi import"):
                    if "Request" not in line:
                        lines[i] = line.rstrip() + ", Request"
                    break
            new_src = "\n".join(lines)
    p.write_text(new_src, encoding="utf-8")
    print("✅ /api/chat: now accepts JSON + Form + plain body")
else:
    print("⚠️ chat pattern not matched")
