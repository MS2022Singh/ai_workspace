from pathlib import Path
import ast, re

e = Path("core/llm/engine.py")
src = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

print("BEFORE:")
for line in src.split("\n"):
    if any(k in line for k in ["frequency_penalty", "presence_penalty",
                                "repeat_penalty", "extra_body",
                                "DEFAULT_MODEL", "MODEL_MAP"]):
        print("  " + line.strip()[:120])

# ---- 1. Remove incompatible params ----
src = re.sub(r'\n\s*frequency_penalty\s*=[^,\n]+,', '', src)
src = re.sub(r'\n\s*presence_penalty\s*=[^,\n]+,', '', src)
src = re.sub(r'\n\s*extra_body\s*=\s*\{[^}]*\},', '', src)

# ---- 2. Force litellm.drop_params globally ----
if "litellm.drop_params" not in src:
    src = src.replace(
        "import litellm\n",
        "import litellm\nlitellm.drop_params = True\n",
        1
    )

# ---- 3. Fix DEFAULT_MODEL to a strong 8B model ----
src = re.sub(
    r'DEFAULT_MODEL\s*=\s*["\'][^"\']+["\']',
    'DEFAULT_MODEL = "ollama/llama3.1:8b"',
    src
)

# ---- 4. Ensure MODEL_MAP["auto"] doesn't route to llama3.2:3b ----
src = re.sub(
    r'"auto":\s*"ollama/llama3\.2:3b"',
    '"auto": "ollama/llama3.1:8b"',
    src
)

e.write_text(src, encoding="utf-8")

print("\nAFTER:")
for line in src.split("\n"):
    if any(k in line for k in ["frequency_penalty", "presence_penalty",
                                "repeat_penalty", "extra_body",
                                "DEFAULT_MODEL", "drop_params", "litellm.drop"]):
        print("  " + line.strip()[:120])

ast.parse(src)
print("\n[OK] engine.py syntax OK")
print("[OK] Incompatible params removed, drop_params=True set, model fixed")
