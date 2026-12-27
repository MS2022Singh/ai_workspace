"""
Pluggable image-generation backend (Layer 2).
============================================

A single adapter that routes a generation request to one of:
  * "procedural" — the local, offline generator in image_gen (default).
  * "sd_api"     — an Automatic1111 / ComfyUI-compatible REST endpoint
                   (POST /sdapi/v1/txt2img -> {"images": [b64,...]}).

The sd_api endpoint may be LOCAL (localhost — free, private, no permission
needed) or EXTERNAL (a self-hosted remote / cloud host — requires the OS
Network permission to be ON, and an optional API key supplied via the
AIWS_IMAGE_KEY environment variable, never stored in the repo).

Design rules honored:
  * Default is procedural: nothing leaves the device until the user both
    configures an external endpoint AND grants Network permission.
  * Any backend error falls back to the procedural generator with a note,
    so generation never hard-fails.
  * No paid provider is hardcoded or contacted; the endpoint is user-set.
"""
import os, json, uuid, base64, urllib.request, urllib.parse

from .image_gen import render_card, OUT, BASE

CONFIG_PATH = os.path.join(BASE, "image_backend.json")

DEFAULT_CONFIG = {
    "mode": "procedural",                 # "procedural" | "sd_api" | "free_cloud"
    "endpoint": "http://127.0.0.1:7860",  # A1111/ComfyUI-compatible base URL
    "auth_header": "Authorization",       # header name for the key (if any)
    "auth_prefix": "Bearer",              # prefix before the key value
    "steps": 22,
    "width": 512,
    "height": 512,
    "timeout": 180,
}
_ALLOWED_MODES = ("procedural", "sd_api", "free_cloud")
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")

# A free, no-key text-to-image service (from the public-apis ecosystem). GET the
# prompt as a path and it returns the image bytes directly — no account, no key.
# External, so it only runs when Network permission is ON; falls back to
# procedural on any error. No paid provider is contacted.
_FREE_CLOUD_BASE = "https://image.pollinations.ai/prompt/"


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
    """Merge a validated patch into the stored config. Returns the new config."""
    cfg = get_config()
    patch = patch or {}
    if "mode" in patch and patch["mode"] in _ALLOWED_MODES:
        cfg["mode"] = patch["mode"]
    if "endpoint" in patch and isinstance(patch["endpoint"], str):
        cfg["endpoint"] = patch["endpoint"].strip()[:300]
    if "auth_header" in patch and isinstance(patch["auth_header"], str):
        cfg["auth_header"] = patch["auth_header"].strip()[:60]
    if "auth_prefix" in patch and isinstance(patch["auth_prefix"], str):
        cfg["auth_prefix"] = patch["auth_prefix"].strip()[:20]
    for k in ("steps", "width", "height", "timeout"):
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
    """UI-facing snapshot (never leaks the key value itself)."""
    cfg = get_config()
    return {
        "mode": cfg["mode"],
        "endpoint": cfg["endpoint"],
        "is_local": _is_local(cfg["endpoint"]),
        "key_set": bool(os.environ.get("AIWS_IMAGE_KEY", "")),
        "auth_header": cfg["auth_header"],
        "steps": cfg["steps"], "width": cfg["width"], "height": cfg["height"],
    }


def probe(network_allowed=False):
    """Test whether the configured AI endpoint is reachable. A1111-aware:
    reports the SD models it serves. Returns {reachable, detail}."""
    from . import net_util as net
    cfg = get_config()
    if cfg["mode"] == "free_cloud":
        if not network_allowed:
            return {"reachable": False, "detail": "Network permission is OFF — the free cloud service is blocked. Turn it on in Permission Policy."}
        try:
            raw = _get_bytes(_FREE_CLOUD_BASE + urllib.parse.quote("a blue circle", safe="") + "?width=64&height=64&nologo=true", 15)
            return {"reachable": bool(raw and len(raw) > 128), "detail": "Free cloud image service responded." if raw else "No image returned."}
        except Exception as e:
            return {"reachable": False, "detail": "Unreachable: %s" % str(e)[:120]}
    if cfg["mode"] != "sd_api":
        return {"reachable": None, "detail": "Engine is Procedural (local). Switch to an AI engine to test a connection."}
    endpoint = (cfg["endpoint"] or "").rstrip("/")
    if not endpoint:
        return {"reachable": False, "detail": "No endpoint set."}
    local = _is_local(endpoint)
    if not local and not network_allowed:
        return {"reachable": False, "detail": "Network permission is OFF — external endpoint blocked. Turn it on in Permission Policy."}
    try:
        data = net.get_json(endpoint + "/sdapi/v1/sd-models", bypass_proxy=local, timeout=8)
        names = [m.get("model_name") or m.get("title") for m in (data or []) if isinstance(m, dict)]
        names = [n for n in names if n][:3]
        return {"reachable": True, "detail": "Connected. SD models: " + (", ".join(names) or "none loaded")}
    except Exception:
        try:
            code = net.get_raw(endpoint, bypass_proxy=local, timeout=6)
            return {"reachable": True, "detail": "Endpoint responded (HTTP %s) but not the A1111 model API — generation will still be attempted." % code}
        except Exception as e:
            return {"reachable": False, "detail": "Unreachable: %s" % str(e)[:120]}


def _post_json(url, body, headers, bypass_proxy, timeout):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    if bypass_proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    else:
        opener = urllib.request.build_opener()
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _procedural(prompt, note=None):
    uri, _ = render_card(prompt)
    out = {"status": "ok", "result": uri, "backend": "procedural"}
    if note:
        out["note"] = note
    return out


def _get_bytes(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "AI-Workspace-OS"})
    with urllib.request.build_opener().open(req, timeout=timeout) as resp:
        return resp.read()


def _free_cloud(prompt, cfg, network_allowed):
    """Free, keyless cloud text-to-image. External -> needs Network permission."""
    if not network_allowed:
        return _procedural(prompt, "Network permission is OFF, so the free cloud image "
                           "service is blocked. Used the local procedural generator.")
    try:
        w, h = int(cfg["width"]), int(cfg["height"])
        url = (_FREE_CLOUD_BASE + urllib.parse.quote(prompt, safe="")
               + "?width=%d&height=%d&nologo=true" % (w, h))
        raw = _get_bytes(url, int(cfg["timeout"]))
        if not raw or len(raw) < 128:
            raise RuntimeError("empty image")
        mime = "image/jpeg" if raw[:2] == b"\xff\xd8" else "image/png"
        ext = "jpg" if mime == "image/jpeg" else "png"
        path = os.path.join(OUT, "%s.%s" % (uuid.uuid4().hex, ext))
        with open(path, "wb") as fh:
            fh.write(raw)
        return {"status": "ok",
                "result": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode()),
                "backend": "free_cloud", "endpoint": "external"}
    except Exception as exc:
        return _procedural(prompt, "Free cloud image service error (%s) — used local "
                           "procedural instead." % str(exc)[:160])


def generate(prompt, network_allowed=False):
    """Generate an image for `prompt`. Returns
    {status, result(data-uri), backend, note?}. Never raises."""
    prompt = (prompt or "untitled").strip() or "untitled"
    cfg = get_config()
    if cfg["mode"] == "free_cloud":
        return _free_cloud(prompt, cfg, network_allowed)
    if cfg["mode"] != "sd_api":
        return _procedural(prompt)

    endpoint = (cfg["endpoint"] or "").rstrip("/")
    if not endpoint:
        return _procedural(prompt, "No AI endpoint configured — used local procedural.")
    local = _is_local(endpoint)
    if not local and not network_allowed:
        return _procedural(
            prompt,
            "Network permission is OFF, so the external AI endpoint is blocked. "
            "Used the local procedural generator. Grant Network permission to use it.",
        )
    try:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        key = os.environ.get("AIWS_IMAGE_KEY", "")
        if key and cfg.get("auth_header"):
            prefix = cfg.get("auth_prefix", "")
            headers[cfg["auth_header"]] = (prefix + " " if prefix else "") + key
        body = {
            "prompt": prompt,
            "steps": int(cfg["steps"]),
            "width": int(cfg["width"]),
            "height": int(cfg["height"]),
        }
        data = _post_json(endpoint + "/sdapi/v1/txt2img", body, headers,
                          bypass_proxy=local, timeout=int(cfg["timeout"]))
        images = data.get("images") or data.get("data") or []
        if not images:
            raise RuntimeError("backend returned no image")
        b64 = images[0]
        if isinstance(b64, dict):
            b64 = b64.get("b64_json") or b64.get("image") or ""
        if b64.startswith("data:"):
            b64 = b64.split(",", 1)[1]
        raw = base64.b64decode(b64)
        path = os.path.join(OUT, "%s.png" % uuid.uuid4().hex)
        with open(path, "wb") as fh:
            fh.write(raw)
        return {"status": "ok",
                "result": "data:image/png;base64," + base64.b64encode(raw).decode(),
                "backend": "sd_api",
                "endpoint": "local" if local else "external"}
    except Exception as exc:
        return _procedural(prompt, "AI backend error (%s) — used local procedural instead."
                           % str(exc)[:160])
