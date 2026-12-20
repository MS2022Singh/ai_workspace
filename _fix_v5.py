from pathlib import Path
import re

ROOT = Path(r"C:\AI_Workspace\ai_workspace_core")

# ============================================================
# FIX 1: Relax permission middleware.
# ============================================================
perm_file = ROOT / "governance" / "permissions.py"
perm_src = perm_file.read_text(encoding="utf-8")

NEW_CHECK = '''def check(request: Request):
    """Only block specific high-risk endpoints. Everything else allowed."""
    path = request.url.path
    if not path.startswith("/api/"):
        return
    HIGH_RISK = (
        "/api/system/delete",
        "/api/system/shutdown",
        "/api/system/reboot",
        "/api/financial/",
        "/api/delete/",
        "/api/format/",
        "/api/registry/write",
    )
    for prefix in HIGH_RISK:
        if path.startswith(prefix):
            raise HTTPException(
                status_code=403,
                detail="High-risk action requires approval: " + path,
            )
'''

m = re.search(
    r'def check\(request: Request\):[\s\S]*?(?=\n\nPENDING_APPROVALS|\n\n\ndef |\Z)',
    perm_src,
)
if m:
    perm_src = perm_src[:m.start()] + NEW_CHECK + perm_src[m.end():]
    perm_file.write_text(perm_src, encoding="utf-8")
    print("[1] permissions.py: check() relaxed (only HIGH_RISK blocked)")
else:
    print("[1] FAIL: could not find check() to replace")

# ============================================================
# FIX 2: Add rag_engine alias
# ============================================================
vs = ROOT / "core" / "rag" / "vector_store.py"
vsrc = vs.read_text(encoding="utf-8")

if "rag_engine" not in vsrc:
    vsrc += (
        "\n\n"
        "# ---------------------------------------------------------------\n"
        "# Backwards-compat alias - older modules import `rag_engine`.\n"
        "# ---------------------------------------------------------------\n"
        "class _RagEngine:\n"
        "    add_document = staticmethod(add_document)\n"
        "    query = staticmethod(query)\n"
        "    count = staticmethod(count)\n"
        "\n"
        "rag_engine = _RagEngine()\n"
    )
    vs.write_text(vsrc, encoding="utf-8")
    print("[2] vector_store.py: rag_engine alias added")
else:
    print("[2] rag_engine alias already present")

# ============================================================
# FIX 3: Upload message improvement
# ============================================================
html_file = ROOT / "ui" / "index.html"
html = html_file.read_text(encoding="utf-8")

old = ("addAgentBubble('Indexed <b>'+f.name+'</b> \\u00b7 chunks: '"
       "+(d.chunks||0)+' \\u00b7 total: '+(d.total||0));")

new = ("addAgentBubble('Indexed <b>'+f.name+'</b> \\u00b7 chunks: '"
       "+(d.chunks||0)+' \\u00b7 total: '+(d.total||0)"
       "+'<br><span style=\"color:#94a3b8;font-size:12px\">"
       "Ready \\u2014 describe what to do with this file, then press Enter."
       "</span>');")

if old in html:
    html = html.replace(old, new)
    html_file.write_text(html, encoding="utf-8")
    print("[3] upload message improved")
else:
    print("[3] upload message pattern not found - skipping")

print("\nDONE.")

