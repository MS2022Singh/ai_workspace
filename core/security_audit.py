"""
Defensive local security audit (local-first, read-only).
=======================================================

Audits THIS device and project — never an external target. Checks:
  * Permission posture (network / execute / delete, device access).
  * Accidental secret exposure in project files (reports file + line + kind,
    NEVER the secret value).
  * Local listening ports (flags non-localhost binds).
  * Workspace hygiene (.gitignore coverage of sensitive files).

Read-only. No network. No attack tooling. Never raises.
"""
import os, re, json

BASE = os.path.dirname(os.path.dirname(__file__))

# Directories never worth scanning for secrets.
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "env",
              "dist", "build", ".next", "workspace_downloads", ".idea", ".vscode"}
_TEXT_EXT = {".py", ".js", ".ts", ".json", ".env", ".txt", ".md", ".yml", ".yaml",
             ".ini", ".cfg", ".toml", ".sh", ".ps1", ".html", ".css", ".bat"}
_MAX_FILE = 512 * 1024   # skip files larger than 512 KB

# Secret patterns -> human label. We report that a match exists, never the value.
_SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key block"),
    (re.compile(r"(?i)\b(?:api[_-]?key|secret|token|passwd|password)\b\s*[:=]\s*['\"][^'\"]{8,}['\"]"), "hardcoded credential"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}"), "bearer token"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "API secret key"),
]


def _load_json(name):
    try:
        with open(os.path.join(BASE, name), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _check_permissions():
    findings = []
    perms = _load_json("permissions.json")
    labels = {"network": "Outbound network", "execute": "System command execution",
              "delete": "File deletion"}
    for key, label in labels.items():
        if perms.get(key, False):
            findings.append(("warn", "%s is ENABLED" % label,
                             "Turn it off in Permission Policy when not actively needed — it widens what the workspace can do."))
    access = _load_json("device_access.json")
    for cap in ("screen", "shell", "camera", "microphone", "files"):
        if access.get(cap, False):
            findings.append(("info", "Device access '%s' is granted" % cap,
                             "Revoke it in Permission Policy if you're not using that capability."))
    if not findings:
        findings.append(("ok", "Permissions are locked down",
                         "Network, execution and deletion are all off — minimal attack surface."))
    return findings


def _scan_secrets():
    findings = []
    scanned = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            if fn == ".env" or fn.endswith(".env"):
                findings.append(("warn", ".env file present: %s" % os.path.relpath(os.path.join(root, fn), BASE),
                                 "Ensure it is git-ignored so secrets never get committed."))
            if ext not in _TEXT_EXT:
                continue
            path = os.path.join(root, fn)
            try:
                if os.path.getsize(path) > _MAX_FILE:
                    continue
                with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                    for lineno, line in enumerate(fh, 1):
                        if len(line) > 4000:
                            continue
                        for rx, label in _SECRET_PATTERNS:
                            if rx.search(line):
                                findings.append(("crit", "Possible %s" % label,
                                                 "%s:%d — move it to an environment variable and rotate it if it was committed."
                                                 % (os.path.relpath(path, BASE), lineno)))
                                break
                scanned += 1
            except Exception:
                continue
    if not any(sev == "crit" for sev, _, _ in findings):
        findings.append(("ok", "No hardcoded secrets detected",
                         "Scanned %d project text files; none matched known secret patterns." % scanned))
    return findings


def _check_ports():
    findings = []
    try:
        import psutil
        seen = set()
        for c in psutil.net_connections(kind="inet"):
            if c.status != getattr(psutil, "CONN_LISTEN", "LISTEN"):
                continue
            if not c.laddr:
                continue
            ip, port = c.laddr[0], c.laddr[1]
            key = (ip, port)
            if key in seen:
                continue
            seen.add(key)
            public = ip not in ("127.0.0.1", "::1")
            sev = "warn" if public else "info"
            where = "all interfaces (%s)" % ip if public else "localhost only"
            findings.append((sev, "Listening port %d" % port,
                             "Bound to %s." % where + (" Exposed beyond this machine — confirm it should be."
                                                       if public else "")))
        if not findings:
            findings.append(("ok", "No listening ports found", "Nothing is accepting inbound connections."))
    except Exception as e:
        findings.append(("info", "Port check unavailable", str(e)[:120]))
    return findings


def _check_hygiene():
    findings = []
    gi_path = os.path.join(BASE, ".gitignore")
    try:
        with open(gi_path, "r", encoding="utf-8") as fh:
            gi = fh.read()
    except Exception:
        gi = ""
    wanted = {".env": ".env (environment secrets)", "backend.json": "AI backend configs"}
    missing = [label for pat, label in wanted.items() if pat not in gi]
    if missing:
        findings.append(("info", ".gitignore could cover more",
                         "Consider ignoring: %s" % ", ".join(missing)))
    else:
        findings.append(("ok", ".gitignore covers sensitive files", "Backend configs and .env are ignored."))
    return findings


_WEIGHT = {"crit": 25, "warn": 8, "info": 0, "ok": 0}


def run_audit():
    groups = [
        ("Permission posture", _check_permissions()),
        ("Secret exposure", _scan_secrets()),
        ("Listening ports", _check_ports()),
        ("Workspace hygiene", _check_hygiene()),
    ]
    findings = []
    score = 100
    for group, items in groups:
        for sev, title, detail in items:
            score -= _WEIGHT.get(sev, 0)
            findings.append({"group": group, "severity": sev, "title": title, "detail": detail})
    score = max(0, score)
    level = "good" if score >= 85 else ("fair" if score >= 60 else "attention")
    crit = sum(1 for f in findings if f["severity"] == "crit")
    warn = sum(1 for f in findings if f["severity"] == "warn")
    summary = "Security posture: %s (%d/100). %d critical, %d warnings." % (level.upper(), score, crit, warn)
    return {"status": "ok", "score": score, "level": level, "summary": summary, "findings": findings}
