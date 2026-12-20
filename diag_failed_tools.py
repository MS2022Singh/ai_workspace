import json
from pathlib import Path

catalog_path = Path("catalog/registry/tools.json")
catalog = json.loads(catalog_path.read_text(encoding="utf-8"))

# Find all "registered" (failed clone) tools
failed = [name for name, info in catalog.items() if info.get("status") != "cloned"]

print("Tools with failed clone (status=registered):")
for name in failed:
    print(f"  - {name}: {catalog[name].get('clone_error', 'no error recorded')[:80]}")

# Ask user to remove them
if failed:
    print(f"\nRemove these {len(failed)} failed tools? Run:")
    print(f"  foreach ($n in @({','.join(chr(39)+n+chr(39) for n in failed)})) {{")
    print(f"    Invoke-RestMethod -Uri 'http://localhost:8000/api/tools/remove' -Method Post -Body (@{{name=$n}} | ConvertTo-Json) -ContentType 'application/json'")
    print(f"  }}")
