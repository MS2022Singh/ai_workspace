import os

# Define the potential backend locations
potential_files = [
    r'C:\AI_Workspace\ai_workspace_core\main.py',
    r'C:\AI_Workspace\ai_workspace_core\app.py',
    r'C:\AI_Workspace\ai_workspace_core\backend\app.py'
]

patched = False

for main_file in potential_files:
    if os.path.exists(main_file):
        with open(main_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Only patch if FastAPI is initialized here
        if 'FastAPI()' in content:
            print(f"Patching backend file: {main_file}")
            
            # Fix 1: Ensure heavy routes are threaded
            content = content.replace('async def scan_tools()', 'def scan_tools()')
            content = content.replace('async def chat()', 'def chat()')
            
            # Fix 2: Ensure CORS is fully open for local testing
            if 'CORSMiddleware' not in content:
                cors_code = '''
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
'''
                content = content.replace('app = FastAPI()', 'app = FastAPI()\n' + cors_code)

            with open(main_file, 'w', encoding='utf-8') as f:
                f.write(content)
            patched = True
            break

if not patched:
    print("Could not find the FastAPI initialization file. Please check the paths.")
