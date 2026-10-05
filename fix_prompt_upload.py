from pathlib import Path
p = Path("core/llm/engine.py")
src = p.read_text(encoding="utf-8")

# Append a rule about not inventing uploads
if "do not invent" not in src.lower():
    src = src.replace(
        'system_prompt = get_system_prompt(mode)',
        '''system_prompt = get_system_prompt(mode)
    system_prompt += "\\n\\nCRITICAL: Do not assume or invent that a file was uploaded. If no user message is present, say so directly."'''
    )
    p.write_text(src, encoding="utf-8")
    print("PATCHED: engine.py — LLM will not invent 'uploaded file' narratives")
else:
    print("SKIP: already patched")
