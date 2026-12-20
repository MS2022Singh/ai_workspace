import glob
import re

print("--- Finding Agent UI Files ---")
html_files = glob.glob("*.html") + glob.glob("**/index.html", recursive=True)
html_files = [f for f in html_files if "node_modules" not in f and "archive" not in f and "dist" not in f]

found = False
for f in html_files:
    try:
        with open(f, "r", encoding="utf-8") as file:
            content = file.read()
        
        if "Start Agent" in content or "Waiting..." in content:
            print(f"\n[FOUND UI IN]: {f}")
            # Extract the HTML snippet around the button
            match = re.search(r'(.{0,600}Start Agent.{0,600})', content, re.DOTALL)
            if match:
                print("--- HTML SNIPPET ---")
                print(match.group(1).strip())
                print("--------------------")
            found = True
            break
    except Exception as e:
        pass

if not found:
    print("Could not find 'Start Agent' in any HTML file. It might be generated dynamically by JS.")
