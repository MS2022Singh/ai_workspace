import os
import chromadb
from sentence_transformers import SentenceTransformer

DB_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "memory", "vector", "chroma_db")
os.makedirs(DB_DIR, exist_ok=True)

class RAGEngine:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=DB_DIR)
        self.collection = self.client.get_or_create_collection(name="workspace_knowledge")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')

    def add_document(self, doc_id: str, text: str, source: str = "web"):
        embedding = self.model.encode(text).tolist()
        self.collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[{"source": source}]
        )

    def query_context(self, query: str, n_results: int = 3, max_distance: float = 1.6) -> str:
        """Retrieve verified context ONLY if the query is semantically close to ingested content.

        max_distance: L2 distance threshold. Lower = stricter. 
        Chunks with distance > max_distance are discarded to prevent RAG from 
        hijacking unrelated queries.
        """
        if self.collection.count() == 0:
            return ""

        # Heuristic: skip RAG for very short / conversational queries
        q = (query or "").strip().lower()
        if len(q.split()) < 2:
            return ""

        embedding = self.model.encode(query).tolist()
        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=min(n_results * 2, self.collection.count()),
            include=["documents", "distances"]
        )

        docs = results.get("documents", [[]])[0]
        distances = results.get("distances", [[]])[0]

        # Keep only chunks within threshold
        kept = [d for d, dist in zip(docs, distances) if dist is not None and dist <= max_distance]

        if not kept:
            return ""

        return "\n---\n".join(kept[:n_results])

rag_engine = RAGEngine()