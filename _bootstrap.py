# _bootstrap.py — one-shot file creator for AI Workspace
import os
from pathlib import Path

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")

FILES = {}

# --- empty package markers ---------------------------------------------------
FILES[r"core\__init__.py"]                = ""
FILES[r"core\converters\__init__.py"]     = ""
FILES[r"core\rag\__init__.py"]            = ""
FILES[r"core\tools\__init__.py"]          = ""
FILES[r"core\media\__init__.py"]          = ""
FILES[r"core\prompts\__init__.py"]        = ""

# --- converters/pdf_converter.py --------------------------------------------
FILES[r"core\converters\pdf_converter.py"] = r'''import os
from fpdf import FPDF

FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
REGULAR = os.path.join(FONT_DIR, "segoeui.ttf")
BOLD    = os.path.join(FONT_DIR, "segoeuib.ttf")

def text_to_pdf(text: str, out_path: str) -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("UI", "", REGULAR)
    pdf.add_font("UI", "B", BOLD)
    pdf.set_font("UI", size=11)
    for line in text.split("\n"):
        pdf.multi_cell(0, 6, line if line.strip() else " ")
    pdf.output(out_path)
    return out_path
'''

# --- rag/vector_store.py -----------------------------------------------------
FILES[r"core\rag\vector_store.py"] = r'''import os, hashlib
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
'''

# --- rag/ingestor.py ---------------------------------------------------------
FILES[r"core\rag\ingestor.py"] = r'''import os, requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
import docx
from trafilatura import extract

def ingest_url(url):
    r = requests.get(url, timeout=20, headers={"User-Agent": "AIWorkspace/1.0"})
    r.raise_for_status()
    text = extract(r.text) or BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
    return text, url

def ingest_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        reader = PdfReader(path)
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
    elif ext == ".docx":
        text = "\n".join(p.text for p in docx.Document(path).paragraphs)
    elif ext in (".txt", ".md", ".csv", ".json"):
        text = open(path, "r", encoding="utf-8", errors="replace").read()
    else:
        raise ValueError("Unsupported: " + ext)
    return text, path
'''

# --- tools/tool_scanner.py ---------------------------------------------------
FILES[r"core\tools\tool_scanner.py"] = r'''import json, subprocess
from pathlib import Path

BASE     = Path(__file__).resolve().parents[2]
TOOLS_DIR = BASE / "tools"
REGISTRY  = BASE / "catalog" / "tools_registry.json"
RUNNABLE  = ("main.py", "cli.py", "app.py", "run.py")

def scan():
    found = []
    if not TOOLS_DIR.exists():
        return found
    for entry in TOOLS_DIR.iterdir():
        if not entry.is_dir():
            continue
        scripts = [s for s in RUNNABLE if (entry / s).exists()]
        readme  = next((entry / n for n in ("README.md", "readme.md", "README")
                        if (entry / n).exists()), None)
        found.append({
            "name": entry.name,
            "path": str(entry),
            "scripts": scripts,
            "has_readme": bool(readme),
            "readme": readme.read_text(encoding="utf-8", errors="replace")[:4000] if readme else "",
        })
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(found, indent=2), encoding="utf-8")
    return found

def execute(name, args, timeout=120):
    entry = TOOLS_DIR / name
    if not entry.exists() or not entry.is_dir():
        return {"status": "error", "msg": "tool not found"}
    script = next((s for s in RUNNABLE if (entry / s).exists()), None)
    if not script:
        return {"status": "error", "msg": "no runnable entrypoint"}
    cmd = ["python", str(entry / script)] + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, cwd=str(entry))
        return {"status": "ok", "stdout": p.stdout[-8000:],
                "stderr": p.stderr[-4000:], "code": p.returncode}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
'''

# --- writer ------------------------------------------------------------------
for rel, content in FILES.items():
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print("WROTE", p)

print("\nDONE — {} files created/updated.".format(len(FILES)))