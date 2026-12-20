import os
import re

main_file = r'C:\AI_Workspace\ai_workspace_core\main.py'

if os.path.exists(main_file):
    with open(main_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Fix the syntax error: Revert 'def' back to 'async def' ONLY if it's not already async
    content = re.sub(r'(?<!async )def scan_tools', 'async def scan_tools', content)
    content = re.sub(r'(?<!async )def chat', 'async def chat', content)
    
    # 2. Remove any accidental double-async from previous patches
    content = content.replace('async async def', 'async def')

    with open(main_file, 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: Backend syntax error fixed. Functions reverted to 'async def'.")
else:
    print("ERROR: main.py not found.")
