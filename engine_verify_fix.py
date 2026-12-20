from pathlib import Path
import ast, re

e = Path("core/llm/engine.py")
src = e.read_bytes().decode("utf-8-sig").lstrip("\ufeff")

print("BEFORE patch:")
for line in src.split("\n"):
    if "temperature" in line or "max_tokens" in line or "timeout" in line:
        print("  " + line.strip())

# Add anti-loop params to the litellm call
# Find any existing acompletion call and inject params
if "frequency_penalty" not in src:
    # Add to all acompletion kwargs dicts
    src = re.sub(
        r'"timeout":\s*\d+',
        '"timeout": 300,\n            "frequency_penalty": 0.5,\n            "presence_penalty": 0.3,\n            "repeat_penalty": 1.2',
        src
    )
    src = re.sub(
        r'"max_tokens":\s*\d+',
        '"max_tokens": 1500',
        src
    )
    # Ollama-specific: pass through options
    src = re.sub(
        r'return await litellm\.acompletion\(\*\*kwargs\)',
        'return await litellm.acompletion(**kwargs)',
        src
    )

e.write_text(src, encoding="utf-8")

print("\nAFTER patch:")
for line in src.split("\n"):
    if "temperature" in line or "max_tokens" in line or "timeout" in line or "frequency" in line:
        print("  " + line.strip())

ast.parse(src)
print("\n[OK] engine.py syntax OK")
