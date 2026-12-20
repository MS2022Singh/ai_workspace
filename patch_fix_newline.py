from pathlib import Path
p = Path("main.py")
src = p.read_text(encoding="utf-8")
# The broken pattern is: text.split(" + actual-newline + ")
broken = 'text.split("' + chr(10) + '")'
count = src.count(broken)
src = src.replace(broken, 'text.split(chr(10))')
p.write_text(src, encoding="utf-8")
print(f"Fixed {count} broken string(s) in main.py")
