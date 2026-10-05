import re
from pathlib import Path

p = Path("main.py")
src = p.read_text(encoding="utf-8")

if "memory_ingest_endpoint" in src:
    print("SKIP: /api/memory already present")
    raise SystemExit(0)

# Find the generic_panel_handler and split memory out of it
marker = '@app.post("/api/audio")'
if marker not in src:
    print("ERROR: marker not found")
    raise SystemExit(1)

new_block = '''@app.post("/api/memory")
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


'''

src = src.replace(marker, new_block + marker, 1)
p.write_text(src, encoding="utf-8")
print("✅ Re-inserted /api/memory endpoint")
