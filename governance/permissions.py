import os, json
from fastapi import Request, HTTPException

_POLICY_FILE = os.path.join(os.path.dirname(__file__), "policies", "policy.json")

DEFAULT_POLICY = {
  "roles": {
    "user":  ["/api/chat", "/api/learn/*", "/api/modes*", "/api/generate/*",
              "/api/convert", "/api/device/*", "/api/tools/*", "/api/logs/*"],
    "admin": ["/api/*"]
  },
  "level3_requires_approval": [
    "/api/tools/execute"
  ]
}

def _load():
    if not os.path.exists(_POLICY_FILE):
        os.makedirs(os.path.dirname(_POLICY_FILE), exist_ok=True)
        with open(_POLICY_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_POLICY, f, indent=2)
        return DEFAULT_POLICY
    with open(_POLICY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def _match(path, patterns):
    import fnmatch
    return any(fnmatch.fnmatch(path, p) for p in patterns)

def check(request: Request):
    """Only block specific high-risk endpoints. Everything else allowed."""
    path = request.url.path
    if not path.startswith("/api/"):
        return
    HIGH_RISK = (
        "/api/system/delete",
        "/api/system/shutdown",
        "/api/system/reboot",
        "/api/financial/",
        "/api/delete/",
        "/api/format/",
        "/api/registry/write",
    )
    for prefix in HIGH_RISK:
        if path.startswith(prefix):
            raise HTTPException(
                status_code=403,
                detail="High-risk action requires approval: " + path,
            )


PENDING_APPROVALS = {}

def request_approval(payload):
    import uuid
    rid = uuid.uuid4().hex
    PENDING_APPROVALS[rid] = {"payload": payload, "status": "pending"}
    return rid

def decide_approval(rid, decision):
    if rid not in PENDING_APPROVALS:
        return {"status": "unknown"}
    PENDING_APPROVALS[rid]["status"] = decision
    return PENDING_APPROVALS[rid]
