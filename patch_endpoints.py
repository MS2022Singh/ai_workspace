import os

main_file = r'C:\AI_Workspace\ai_workspace_core\main.py'

if os.path.exists(main_file):
    with open(main_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Only add these if they don't exist yet to prevent duplicates
    if '/api/web/scrape' not in content:
        new_endpoints = '''

# ==========================================
# NEW FUNCTIONAL ENDPOINTS (MILESTONE 2)
# ==========================================
import json
import requests
from bs4 import BeautifulSoup
from fastapi import UploadFile, File
import shutil

PERMISSIONS_FILE = "permissions.json"

# 1. Persistent Permissions
@app.get("/api/permissions")
def get_permissions():
    if os.path.exists(PERMISSIONS_FILE):
        with open(PERMISSIONS_FILE, "r") as f:
            return json.load(f)
    return {"network": False, "delete": False, "execute": False}

@app.post("/api/permissions")
async def update_permissions(perms: dict):
    with open(PERMISSIONS_FILE, "w") as f:
        json.dump(perms, f)
    return {"status": "success", "permissions": perms}

# 2. Real Web Scraping (Bypasses permission if network is false)
@app.post("/api/web/scrape")
async def scrape_web(payload: dict):
    perms = await get_permissions()
    if not perms.get("network", False):
        return {"error": "Permission Denied. Enable 'Allow Network Access' in Permission Policy tab."}
    
    url = payload.get("url")
    if not url:
        return {"error": "No URL provided"}
        
    try:
        # Basic scrape using requests and BeautifulSoup
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')
        title = soup.title.string if soup.title else "No Title"
        paragraphs = [p.text.strip() for p in soup.find_all('p') if p.text.strip()]
        return {
            "status": "success", 
            "title": title, 
            "snippet": " ".join(paragraphs[:3]), # First 3 paragraphs
            "length": len(response.text)
        }
    except Exception as e:
        return {"error": str(e)}

# 3. Real File Upload
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    os.makedirs("workspace_downloads", exist_ok=True)
    file_path = os.path.join("workspace_downloads", file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"status": "success", "filename": file.filename, "saved_to": file_path}

'''
        content += new_endpoints
        with open(main_file, 'w', encoding='utf-8') as f:
            f.write(content)
        print("Backend endpoints injected successfully.")
    else:
        print("Endpoints already exist.")
