from pathlib import Path
import re

p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Find /api/code endpoint and rebuild it with multiple result keys
pattern = re.compile(
    r'@app\.post\("/api/code"\)[\s\S]*?(?=\n@app\.)',
    re.MULTILINE
)

new_code = '''@app.post("/api/code")
async def code_endpoint(payload: UniversalPayload):
    text = payload.get_text()
    if not text or text == "(empty message)":
        return {"response": "Provide a coding task.", "result": "empty", "code": ""}
    response = await generate_response(
        user_input=f"Write clean, production-quality, well-commented code for: {text}. Include the full code block.",
        mode="code"
    )
    return {
        "response": response,
        "result": response,
        "code": response,
        "output": response,
        "status": "ok"
    }
'''

new_src, n = pattern.subn(lambda m: new_code, src, count=1)
if n > 0:
    p.write_text(new_src, encoding="utf-8")
    import ast
    ast.parse(new_src)
    print("✅ /api/code: now returns response/result/code/output (multi-key)")
else:
    print("⚠️ code pattern not matched")
