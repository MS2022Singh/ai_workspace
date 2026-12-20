from pathlib import Path

# Update mode_manager with a friendlier anti-hallucination rule
p = Path("core/prompts/mode_manager.py")
src = p.read_text(encoding="utf-8")

# Replace the too-strict auto mode
import re
src = re.sub(
    r'"auto":\s*"[^"]*"',
    '"auto": "You are a calm, highly competent, technically precise AI assistant. Be concise by default. Answer questions using your general knowledge freely. Only cite a source if it is provided in a VERIFIED CONTEXT section below — otherwise, answer from general knowledge WITHOUT claiming or inventing specific sources. If you genuinely don\'t know something, say so plainly."',
    src,
    count=1
)
src = re.sub(
    r'"phd":\s*"[^"]*"',
    '"phd": "You are teaching at a PhD level. Start from first principles, explain foundational theories, include historical evolution, and recommend reading. Use the VERIFIED CONTEXT section if provided for citations. If no context is provided, answer from general knowledge and clearly state that citations are not available for this response."',
    src,
    count=1
)
p.write_text(src, encoding="utf-8")
print("✅ mode_manager.py: prompts loosened (allow general knowledge, prevent blanket refusal)")

# Update engine.py to send a clearer no-context message
e = Path("core/llm/engine.py")
esrc = e.read_text(encoding="utf-8")
old = '''        system_prompt += (
            "\\n\\n[NO VERIFIED CONTEXT PROVIDED — Do not cite any source. "
            "If the user asks for citations, respond: "
            "'I couldn't verify this from an authoritative source.']"
        )'''
new = '''        system_prompt += (
            "\\n\\n[NO VERIFIED CONTEXT PROVIDED for this turn. Answer using "
            "your general knowledge. Do NOT fabricate specific source citations "
            "(author names, papers, URLs) since you have none to reference — but "
            "DO still answer the user's question fully. Only decline if you truly "
            "have no relevant knowledge to share.]"
        )'''
if old in esrc:
    esrc = esrc.replace(old, new)
    e.write_text(esrc, encoding="utf-8")
    print("✅ engine.py: no-context prompt loosened")
else:
    print("⚠️ engine.py: pattern not matched — manually inspect")
