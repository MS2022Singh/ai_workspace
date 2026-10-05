from pathlib import Path
p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Add a startup note about timeout
if "MODEL_TIMEOUT_SECONDS" not in src:
    marker = "app = FastAPI(title="
    idx = src.find(marker)
    if idx > 0:
        # Find end of that line
        end = src.find("\n", idx)
        addition = '\n\n# Extend for CPU-only local models\nMODEL_TIMEOUT_SECONDS = 300\n'
        src = src[:end] + addition + src[end:]
        p.write_text(src, encoding="utf-8")
        print("✅ Added MODEL_TIMEOUT_SECONDS note")
    else:
        print("⚠️ FastAPI init not found")
else:
    print("SKIP: already noted")
