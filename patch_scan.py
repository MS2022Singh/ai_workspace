import os

main_file = r'C:\AI_Workspace\ai_workspace_core\main.py'

if os.path.exists(main_file):
    with open(main_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Force all heavy scan/chat routes to be synchronous (def) so FastAPI offloads them to a threadpool
    content = content.replace('async def scan_tools', 'def scan_tools')
    content = content.replace('async def chat', 'def chat')
    
    # Add a mock /api/tools endpoint if it doesn't exist so the UI can populate
    if '@app.get("/api/tools")' not in content and '@app.post("/api/tools")' not in content:
        mock_tools_endpoint = '''
@app.get("/api/tools")
def get_tools():
    import time
    time.sleep(2) # Simulate DB scan
    return [
        {"name": "Ollama (Local LLM)", "description": "Local inference engine", "status": "active"},
        {"name": "ChromaDB (Vector Store)", "description": "Semantic memory", "status": "active"},
        {"name": "Whisper (Audio)", "description": "Speech-to-text", "status": "inactive"},
        {"name": "Browser-Use (Web)", "description": "Autonomous browser", "status": "active"}
    ]

'''
        content += mock_tools_endpoint

    with open(main_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Backend patched for async safety and tool endpoint.")
