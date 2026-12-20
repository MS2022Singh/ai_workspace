import os, requests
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
