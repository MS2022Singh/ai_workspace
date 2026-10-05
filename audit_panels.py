import json
import urllib.request
import urllib.error

BASE = "http://localhost:8000"

def post(path, body):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"_error": str(e)}

# Test each panel
tests = [
    ("Research", "/api/research", {"query": "What is a transformer model in AI?"}),
    ("Business",  "/api/business", {"query": "Write a brief business plan summary for a coffee shop"}),
    ("Workflow",  "/api/workflow", {"query": "Build a data pipeline for weather data"}),
    ("Security",  "/api/security", {"query": "https://example.com"}),
    ("Scrape",    "/api/scrape",   {"query": "https://example.com"}),
    ("Video",     "/api/video",    {"query": "A 30-second intro to neural networks"}),
    ("Code",      "/api/code",     {"query": "Write a Python function to compute Fibonacci"}),
    ("Audio",     "/api/audio",    {"query": "Analyze an audio waveform"}),
    ("Memory",    "/api/memory",   {"query": "https://en.wikipedia.org/wiki/Transformer_(deep_learning_architecture)"}),
]

print("=" * 70)
print("PANEL BEHAVIOR AUDIT")
print("=" * 70)
for name, path, body in tests:
    r = post(path, body)
    if "_error" in r:
        print(f"\n[{name}] ❌ ERROR: {r['_error'][:80]}")
    else:
        resp = r.get("response") or r.get("result") or r.get("report") or ""
        preview = str(resp)[:140].replace("\n", " ")
        status = r.get("status", "ok")
        result_tag = r.get("result", "")
        print(f"\n[{name}] status={status} result={result_tag}")
        print(f"  → {preview}...")
