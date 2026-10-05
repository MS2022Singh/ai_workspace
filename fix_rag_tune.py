from pathlib import Path
import re

# --- Part 1: Relax threshold from 1.0 to 1.6 ---
p = Path("core/rag/vector_store.py")
src = p.read_text(encoding="utf-8")

src = src.replace("max_distance: float = 1.0", "max_distance: float = 1.6")
src = src.replace("max_distance: float = 1.0)", "max_distance: float = 1.6)")

# Also lower the word-count skip from 3 to 2 (so "explain Nyquist" still fires)
src = src.replace("if len(q.split()) < 3:", "if len(q.split()) < 2:")

p.write_text(src, encoding="utf-8")
print("PATCHED: RAG threshold 1.0 -> 1.6, min words 3 -> 2")

# --- Part 2: Add debug endpoint to main.py ---
p2 = Path("main.py")
src2 = p2.read_text(encoding="utf-8")

if "/api/rag/debug" in src2:
    print("SKIP: /api/rag/debug already exists")
else:
    addition = '''

# ============================================================
# 13. RAG DEBUG — see real distances to tune threshold
# ============================================================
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
'''
    p2.write_text(src2.rstrip() + addition, encoding="utf-8")
    print("ADDED: /api/rag/debug endpoint")
