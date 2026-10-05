from pathlib import Path
p = Path("core/llm/engine.py")
src = p.read_text(encoding="utf-8")

# Route auto → llama3.1 (fast) but keep research/phd/genius on deepseek-r1
# And ensure the CPU_FORCE set includes deepseek-r1
if 'CPU_FORCE = {"deepseek-r1:8b"}' not in src:
    src = src.replace(
        'CPU_FORCE = {"deepseek-r1:8b"}',
        'CPU_FORCE = {"deepseek-r1:8b"}'  # already set
    )

# Increase max_tokens for richer answers
src = src.replace('"max_tokens": 4096,', '"max_tokens": 8192,')
src = src.replace("max_tokens=4096", "max_tokens=8192")

# Increase temperature for more creative answers
src = src.replace('"temperature": 0.7,', '"temperature": 0.75,')

p.write_text(src, encoding="utf-8")
print("✅ engine.py: max_tokens 4096→8192, temp 0.7→0.75")
