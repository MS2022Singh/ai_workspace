from pathlib import Path
p = Path("main.py")
src = p.read_text(encoding="utf-8")
src = src.replace(
    'text = message or "Analyze uploaded file asset."',
    'text = message or "(empty message)"'
)
p.write_text(src, encoding="utf-8")
print("PATCHED: chat endpoint fallback text changed")
