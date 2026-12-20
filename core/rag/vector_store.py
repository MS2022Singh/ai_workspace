import os, hashlib
from datetime import datetime
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

STORE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "memory", "vector"))
os.makedirs(STORE_DIR, exist_ok=True)

_client = chromadb.PersistentClient(path=STORE_DIR, settings=Settings(anonymized_telemetry=False))
_col = _client.get_or_create_collection(name="knowledge")
_model = SentenceTransformer("all-MiniLM-L6-v2")

def _chunk(text, size=800, overlap=100):
    text = text.strip()
    if not text:
        return []
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i+size])
        i += size - overlap
    return [c for c in chunks if c.strip()]

def add_document(source, text, metadata=None):
    chunks = _chunk(text)
    if not chunks:
        return 0
    ids = [hashlib.sha1((source + ":" + str(i) + ":" + c[:64]).encode()).hexdigest()
           for i, c in enumerate(chunks)]
    metas = [{"source": source, "chunk_index": i,
              "ingested_at": datetime.utcnow().isoformat(),
              **(metadata or {})} for i in range(len(chunks))]
    embeddings = _model.encode(chunks, normalize_embeddings=True).tolist()
    _col.upsert(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metas)
    return len(chunks)

def query(text, k=4):
    if not text.strip():
        return []
    qv = _model.encode([text], normalize_embeddings=True).tolist()
    res = _col.query(query_embeddings=qv, n_results=k)
    return [{"text": d, "meta": m, "score": 1 - s}
            for d, m, s in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])]

def count():
    return _col.count()


# ---------------------------------------------------------------
# Backwards-compat alias - older modules import `rag_engine`.
# ---------------------------------------------------------------
class _RagEngine:
    add_document = staticmethod(add_document)
    query = staticmethod(query)
    count = staticmethod(count)

rag_engine = _RagEngine()
