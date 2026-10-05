from pathlib import Path
p = Path("main.py")
src = p.read_text(encoding="utf-8")
old = '''for para in text.split(chr(10)):
                try:
                    pdf.multi_cell(0, 6, para if para else " ")
                except Exception:
                    pdf.multi_cell(0, 6, para.encode("latin-1", "replace").decode("latin-1"))'''
new = '''for para in text.split(chr(10)):
                safe = para if para else " "
                try:
                    pdf.multi_cell(0, 6, safe)
                except Exception:
                    pdf.multi_cell(0, 6, safe.encode("ascii", "replace").decode("ascii"))'''
if old in src:
    src = src.replace(old, new)
    p.write_text(src, encoding="utf-8")
    print("PATCHED: PDF converter now degrades gracefully for unsupported glyphs")
else:
    print("SKIP: pattern not found")
