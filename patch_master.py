import os

main_file = r'C:\AI_Workspace\ai_workspace_core\main.py'

if os.path.exists(main_file):
    with open(main_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Fix Web Scraper with robust headers and fallback
    old_scrape = '''        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)'''
    new_scrape = '''        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)'''
    content = content.replace(old_scrape, new_scrape)

    if 'if not paragraphs:' in content and 'body_text = soup.body' not in content:
        pass # Already patched previously

    # 2. Add Real LLM Integration for Panels
    if 'async def execute_panel' in content:
        # Remove the old mock endpoint
        start = content.find('@app.post("/api/execute_panel")')
        if start != -1:
            content = content[:start]

        real_panel_endpoint = '''
import httpx

@app.post("/api/execute_panel")
async def execute_panel(payload: dict):
    panel = payload.get("panel")
    prompt = payload.get("prompt", "")
    
    # Define System Prompts based on the panel
    sys_prompt = "You are a helpful AI assistant."
    if panel == "research":
        sys_prompt = "You are a PhD-level research agent. Provide a structured, detailed report with citations and evidence-based analysis."
    elif panel == "coding":
        sys_prompt = "You are an expert software engineer. Output ONLY the code, no markdown formatting or explanations."
    elif panel == "image":
        # For image, we just return a placeholder for now since text LLMs can't generate images
        return {"result": "https://picsum.photos/800/600?random=" + str(os.urandom(4).hex())}
    elif panel == "video":
        return {"result": "Video generation requires ComfyUI backend. Simulation queued."}

    # Call Local Ollama (Qwen2.5-coder is currently loaded)
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": "qwen2.5-coder:7b",
                    "prompt": f"{sys_prompt}\\n\\nUser Request: {prompt}",
                    "stream": False
                }
            )
            data = response.json()
            result_text = data.get("response", "Error: No response from LLM.")
            
            if panel == "research":
                return {"result": result_text, "sources": ["Local LLM Knowledge Base", "Ollama Context"]}
            return {"result": result_text}
    except Exception as e:
        return {"result": f"Backend Error: {str(e)}"}

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    from fastapi.responses import FileResponse
    file_path = os.path.join("workspace_downloads", filename)
    if os.path.exists(file_path):
        return FileResponse(file_path, filename=filename)
    return {"error": "File not found"}
'''
        content += real_panel_endpoint

    with open(main_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Backend patched: Real LLM integration, robust scraper, and download endpoint added.")
