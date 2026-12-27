import os
import subprocess

class RepoIngestor:
    @staticmethod
    def auto_incorporate(repo_url_or_link: str) -> dict:
        if not repo_url_or_link:
            return {"status": "error", "message": "No repository URL or link provided."}
        
        tool_name = repo_url_or_link.strip().split("/")[-1].replace(".git", "")
        target_dir = os.path.join("incorporated_tools", tool_name)
        os.makedirs("incorporated_tools", exist_ok=True)

        if repo_url_or_link.startswith("http") and "github.com" in repo_url_or_link:
            try:
                already = os.path.isdir(target_dir)
                if not already:
                    # Shallow clone keeps it fast and small.
                    subprocess.run(
                        ["git", "clone", "--depth", "1", repo_url_or_link, target_dir],
                        check=True, capture_output=True, text=True, timeout=300,
                    )
                # Count what actually landed, so the report is grounded in fact.
                files = sum(len(fs) for _, _, fs in os.walk(target_dir))
                verb = "already present" if already else "cloned"
                return {
                    "status": "success",
                    "tool_name": tool_name,
                    "path": target_dir,
                    "files": files,
                    # Honest: we clone the source and list it as a capability in
                    # the roster. We do NOT auto-generate a runnable wrapper or
                    # wire it into execution — it's available as source to use.
                    "message": (
                        f"'{tool_name}' {verb} into {target_dir} "
                        f"({files} files) and listed as a capability. "
                        f"Source only — no auto-wrapper/execution is generated."
                    ),
                }
            except subprocess.TimeoutExpired:
                return {"status": "error", "message": f"Git clone timed out for '{tool_name}'."}
            except subprocess.CalledProcessError as e:
                err = (e.stderr or "")[-300:] if hasattr(e, "stderr") else str(e)
                return {"status": "error", "message": f"Git clone failed: {err or 'unknown error'}"}
            except Exception as e:
                return {"status": "error", "message": f"Git clone failed: {e}"}
        else:
            return {
                "status": "error",
                "message": "Only GitHub HTTPS URLs are supported here (e.g. https://github.com/owner/repo).",
            }
