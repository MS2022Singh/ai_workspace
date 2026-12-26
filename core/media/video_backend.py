"""
Pluggable video-generation backend (Layer 2).
============================================

Mirrors image_backend: routes a request to the local procedural clip
generator (default) or an external text-to-video endpoint. External hosts
require the OS Network permission and an optional AIWS_VIDEO_KEY. Any failure
falls back to the procedural generator with a note. No paid provider is
hardcoded or contacted; the endpoint is user-set.

The "api" contract is intentionally generic: POST {prompt, seconds, fps} and
accept a reply carrying either a base64 mp4 ("video"/"data") or a "url".
Common local text-to-video servers are rare, so procedural is the default and
the realistic path today; the adapter keeps the architecture consistent for
when an endpoint is available.
"""
import os, json, uuid, base64, urllib.request, urllib.parse

from .image_gen import OUT, BASE
from .video_gen import render_clip

CONFIG_PATH = os.path.join(BASE, "video_backend.json")

DEFAULT_CONFIG = {
    "mode": "procedural",                 # "procedural" | "api"
    "endpoint": "",                       # external text-to-video base URL
    "path": "/generate",                  # POST path appended to endpoint
    "auth_header": "Authorization",
    "auth_prefix": "Bearer",
    "seconds": 3,
    "fps": 16,
    "timeout": 300,
}
_ALLOWED_MODES = ("procedural", "api")
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")


def get_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            cfg.update({k: saved[k] for k in saved if k in DEFAULT_CONFIG})
    except Exception:
        pass
    return cfg


def set_config(patch):
    cfg = get_config()
    patch = patch or {}
    if "mode" in patch and patch["mode"] in _ALLOWED_MODES:
        cfg["mode"] = patch["mode"]
    for k in ("endpoint", "path", "auth_header", "auth_prefix"):
        if k in patch and isinstance(patch[k], str):
            cfg[k] = patch[k].strip()[:300]
    for k in ("seconds", "fps", "timeout"):
        if k in patch:
            try:
                cfg[k] = max(1, int(patch[k]))
            except (TypeError, ValueError):
                pass
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
    except Exception:
        pass
    return cfg


def _is_local(endpoint):
    host = (urllib.parse.urlparse(endpoint).hostname or "").lower()
    return host in _LOCAL_HOSTS


def status():
    cfg = get_config()
    return {
        "mode": cfg["mode"],
        "endpoint": cfg["endpoint"],
        "is_local": _is_local(cfg["endpoint"]) if cfg["endpoint"] else True,
        "key_set": bool(os.environ.get("AIWS_VIDEO_KEY", "")),
        "seconds": cfg["seconds"], "fps": cfg["fps"],
    }


def probe(network_allowed=False):
    """Test whether the configured text-to-video endpoint is reachable."""
    from . import net_util as net
    cfg = get_config()
    if cfg["mode"] != "api":
        return {"reachable": None, "detail": "Engine is Procedural (local). Switch to AI server to test a connection."}
    endpoint = (cfg["endpoint"] or "").rstrip("/")
    if not endpoint:
        return {"reachable": False, "detail": "No endpoint set."}
    local = _is_local(endpoint)
    if not local and not network_allowed:
        return {"reachable": False, "detail": "Network permission is OFF — external endpoint blocked. Turn it on in Permission Policy."}
    try:
        code = net.get_raw(endpoint, bypass_proxy=local, timeout=6)
        return {"reachable": True, "detail": "Endpoint responded (HTTP %s)." % code}
    except Exception as e:
        return {"reachable": False, "detail": "Unreachable: %s" % str(e)[:120]}


def _post_json(url, body, headers, bypass_proxy, timeout):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if bypass_proxy \
        else urllib.request.build_opener()
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _procedural(prompt, cfg, note=None):
    frames = max(12, int(cfg["seconds"]) * int(cfg["fps"]))
    name, _ = render_clip(prompt, frames=frames, fps=int(cfg["fps"]))
    out = {"status": "ok", "url": "/downloads/" + name, "filename": name,
           "kind": "video", "backend": "procedural"}
    if note:
        out["note"] = note
    return out


def generate(prompt, network_allowed=False):
    """Generate a video for `prompt`. Returns
    {status, url, filename, kind, backend, note?}. Never raises."""
    prompt = (prompt or "untitled").strip() or "untitled"
    cfg = get_config()
    try:
        if cfg["mode"] != "api":
            return _procedural(prompt, cfg)

        endpoint = (cfg["endpoint"] or "").rstrip("/")
        if not endpoint:
            return _procedural(prompt, cfg, "No AI endpoint configured — used local procedural.")
        local = _is_local(endpoint)
        if not local and not network_allowed:
            return _procedural(prompt, cfg,
                               "Network permission is OFF, so the external video endpoint is "
                               "blocked. Used the local procedural generator.")
        try:
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            key = os.environ.get("AIWS_VIDEO_KEY", "")
            if key and cfg.get("auth_header"):
                prefix = cfg.get("auth_prefix", "")
                headers[cfg["auth_header"]] = (prefix + " " if prefix else "") + key
            body = {"prompt": prompt, "seconds": int(cfg["seconds"]), "fps": int(cfg["fps"])}
            data = _post_json(endpoint + (cfg.get("path") or "/generate"), body, headers,
                              bypass_proxy=local, timeout=int(cfg["timeout"]))
            if data.get("url"):
                return {"status": "ok", "url": data["url"], "kind": "video", "backend": "api"}
            b64 = data.get("video") or data.get("data") or ""
            if b64.startswith("data:"):
                b64 = b64.split(",", 1)[1]
            if not b64:
                raise RuntimeError("backend returned no video")
            raw = base64.b64decode(b64)
            name = "%s.mp4" % uuid.uuid4().hex
            with open(os.path.join(OUT, name), "wb") as fh:
                fh.write(raw)
            return {"status": "ok", "url": "/downloads/" + name, "filename": name,
                    "kind": "video", "backend": "api"}
        except Exception as exc:
            return _procedural(prompt, cfg,
                               "AI backend error (%s) — used local procedural instead." % str(exc)[:160])
    except Exception as exc:
        return {"status": "error", "result": "Video generation failed: %s" % str(exc)[:200]}
