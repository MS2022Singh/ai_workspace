from pathlib import Path
p = Path("audit_panels.py")
src = p.read_text(encoding="utf-8")
src = src.replace("timeout=60", "timeout=300")
p.write_text(src, encoding="utf-8")
print("✅ audit_panels.py: timeout 60s → 300s")
