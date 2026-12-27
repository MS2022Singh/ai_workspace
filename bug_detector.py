import os
import ast

class BugDetector:
    @staticmethod
    def scan_and_heal(directory: str = ".") -> dict:
        issues_found = 0
        scanned = 0
        skipped = 0
        logs = []

        for root, _, files in os.walk(directory):
            if "venv" in root or ".git" in root or "__pycache__" in root \
               or "node_modules" in root or "incorporated_tools" in root:
                continue
            for file in files:
                if not file.endswith(".py"):
                    continue
                filepath = os.path.join(root, file)
                try:
                    # Read tolerantly: a stray non-UTF-8 byte (BOM, binary blob
                    # saved as .py) must never crash the whole scan.
                    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                        source = f.read()
                except OSError as e:
                    skipped += 1
                    logs.append(f"[SKIPPED] Could not read {filepath}: {e}")
                    continue
                scanned += 1
                try:
                    ast.parse(source, filename=filepath)
                except SyntaxError as e:
                    issues_found += 1
                    logs.append(f"[BUG] Syntax error in {filepath}:{e.lineno} -> {e.msg}")

        return {
            "status": "active",
            "files_scanned": scanned,
            "files_skipped": skipped,
            "issues_detected": issues_found,
            # Honest: this is a read-only detector. It reports; it does not edit
            # your files, so nothing is "eliminated" unless you fix it.
            "issues_eliminated": 0,
            "details": logs if logs else [f"No syntax errors across {scanned} Python modules (read-only scan)."]
        }
