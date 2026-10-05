import re
from pathlib import Path

p = Path("main.py")
src = p.read_text(encoding="utf-8")

# Find the /api/computer endpoint
pattern = re.compile(
    r'@app\.post\("/api/computer"\)[\s\S]*?(?=\n@app\.)',
    re.MULTILINE
)

new_computer = '''@app.post("/api/computer")
async def computer_endpoint(payload: UniversalPayload):
    """Execute a host command and return stdout/stderr."""
    import subprocess

    cmd = payload.get_text()
    if not cmd or cmd == "(empty message)":
        return {
            "response": "No command provided. Enter a shell command to execute.",
            "result": "No command provided.",
            "status": "empty",
            "output": ""
        }

    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        output = stdout if stdout else stderr
        combined = "STDOUT:\\n" + stdout + ("\\n\\nSTDERR:\\n" + stderr if stderr else "")

        return {
            "response": combined.strip() or "(no output)",
            "result": combined.strip() or "(no output)",
            "output": output,
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": proc.returncode,
            "status": "executed" if proc.returncode == 0 else "error"
        }
    except subprocess.TimeoutExpired:
        return {
            "response": "Command timed out after 30 seconds.",
            "result": "Command timed out after 30 seconds.",
            "status": "timeout"
        }
    except Exception as e:
        return {
            "response": "Command failed: " + str(e),
            "result": "Command failed: " + str(e),
            "status": "error"
        }
'''

new_src, n = pattern.subn(lambda m: new_computer, src, count=1)
if n > 0:
    p.write_text(new_src, encoding="utf-8")
    print("✅ /api/computer: now returns { response, result, output, stdout, stderr, exit_code }")
else:
    print("⚠️ /api/computer pattern not matched — may need manual inspect")
