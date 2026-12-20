from pathlib import Path
import re

p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Find chat_endpoint and add intent routing BEFORE the LLM call
old_marker = '    actual_response = await generate_response(user_input=text, mode=mode, context=rag_context)'
new_block = '''    # --- Intent routing for web search ---
    tl = text.lower().strip()
    web_intent = any(k in tl for k in [
        "search web", "search the web", "look up online", "google ",
        "find online", "search online", "web search"
    ])

    if web_intent:
        import requests as _rq
        from bs4 import BeautifulSoup as _BS
        # Extract query after the intent keyword
        q = text
        for kw in ["search web for", "search the web for", "search online for",
                   "look up online", "find online", "google"]:
            if kw in tl:
                q = text[tl.index(kw) + len(kw):].strip(" :")
                break
        try:
            sr = _rq.get(
                "https://html.duckduckgo.com/html/?q=" + _rq.utils.quote(q),
                timeout=15, headers={"User-Agent": "Mozilla/5.0 AI-Workspace/5.0"}
            )
            soup = _BS(sr.text, "html.parser")
            snippets = []
            for a in soup.select(".result__snippet")[:5]:
                snippets.append(a.get_text(" ", strip=True))
            if snippets:
                return {
                    "response": "Web results for '" + q + "':\\n\\n" + "\\n\\n".join("- " + s for s in snippets),
                    "result": "Web results for '" + q + "':\\n\\n" + "\\n\\n".join("- " + s for s in snippets),
                    "mode_used": "web",
                    "rag_context_used": False,
                    "web_search": True
                }
        except Exception as e:
            return {
                "response": "Web search failed: " + str(e),
                "result": "Web search failed: " + str(e),
                "mode_used": "web",
                "web_search": True
            }

''' + old_marker

if "web_intent" not in src:
    src = src.replace(old_marker, new_block, 1)
    p.write_text(src, encoding="utf-8")
    import ast
    ast.parse(src)
    print("✅ chat: added web-search intent routing")
else:
    print("SKIP: already has web intent")
