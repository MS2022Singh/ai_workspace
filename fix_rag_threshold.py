from pathlib import Path
p = Path("core/rag/vector_store.py")
src = p.read_text(encoding="utf-8")

old_query = '''    def query_context(self, query: str, n_results: int = 3) -> str:
        if self.collection.count() == 0:
            return ""
        embedding = self.model.encode(query).tolist()
        results = self.collection.query(query_embeddings=[embedding], n_results=min(n_results, self.collection.count()))
        docs = results.get("documents", [[]])[0]
        return "\\n---\\n".join(docs)'''

new_query = '''    def query_context(self, query: str, n_results: int = 3, max_distance: float = 1.0) -> str:
        """Retrieve verified context ONLY if the query is semantically close to ingested content.

        max_distance: L2 distance threshold. Lower = stricter. 
        Chunks with distance > max_distance are discarded to prevent RAG from 
        hijacking unrelated queries.
        """
        if self.collection.count() == 0:
            return ""

        # Heuristic: skip RAG for very short / conversational queries
        q = (query or "").strip().lower()
        if len(q.split()) < 3:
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

        return "\\n---\\n".join(kept[:n_results])'''

if old_query in src:
    src = src.replace(old_query, new_query)
    p.write_text(src, encoding="utf-8")
    print("PATCHED: query_context now has distance threshold + short-query skip")
elif "max_distance" in src:
    print("SKIP: already patched")
else:
    print("ERROR: could not find original query_context method")
