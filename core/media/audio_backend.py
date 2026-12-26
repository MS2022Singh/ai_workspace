"""
Pluggable audio-generation backend (Layer 2).
============================================

Mirrors image/video backends: routes to the local procedural synth (default)
or an external text-to-audio endpoint (e.g. a local MusicGen/AudioCraft
server). External hosts require the OS Network permission and an optional
AIWS_AUDIO_KEY. Any failure falls back to procedural with a note. No paid
provider is hardcoded or contacted; the endpoint is user-set.

The "api" contract is generic: POST {prompt, seconds} and accept a reply
carrying a base64 wav/mp3 ("audio"/"data") or a "url".
"""
import os, json, uuid, base64, urllib.request, urllib.parse

from .image_gen import OUT, BASE
from .audio_gen import render_track

CONFIG_PATH = os.path.join(BASE, "audio_backend.json")

DEFAULT_CONFIG = {
    "mode": "procedural",     # "procedural" | "api"
    "endpoint": "",
    "path": "/generate",
    "auth_header": "Authorization",
    "auth_prefix": "Bearer",
    "seconds": 10,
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
    for k in ("seconds", "timeout"):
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
        "key_set": bool(os.environ.get("AIWS_AUDIO_KEY", "")),
        "seconds": cfg["seconds"],
    }


def probe(network_allowed=False):
    """Test whether the configured text-to-audio endpoint is reachable."""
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
    name, _ = render_track(prompt, seconds=int(cfg["seconds"]))
    out = {"status": "ok", "url": "/downloads/" + name, "filename": name,
           "kind": "audio", "backend": "procedural"}
    if note:
        out["note"] = note
    return out


def generate(prompt, network_allowed=False):
    """Generate audio for `prompt`. Returns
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
                               "Network permission is OFF, so the external audio endpoint is "
                               "blocked. Used the local procedural synth.")
        try:
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            key = os.environ.get("AIWS_AUDIO_KEY", "")
            if key and cfg.get("auth_header"):
                prefix = cfg.get("auth_prefix", "")
                headers[cfg["auth_header"]] = (prefix + " " if prefix else "") + key
            body = {"prompt": prompt, "seconds": int(cfg["seconds"])}
            data = _post_json(endpoint + (cfg.get("path") or "/generate"), body, headers,
                              bypass_proxy=local, timeout=int(cfg["timeout"]))
            if data.get("url"):
                return {"status": "ok", "url": data["url"], "kind": "audio", "backend": "api"}
            b64 = data.get("audio") or data.get("data") or ""
            fmt = (data.get("format") or "wav").lower()
            if b64.startswith("data:"):
                b64 = b64.split(",", 1)[1]
            if not b64:
                raise RuntimeError("backend returned no audio")
            raw = base64.b64decode(b64)
            ext = "mp3" if fmt in ("mp3", "mpeg") else "wav"
            name = "%s.%s" % (uuid.uuid4().hex, ext)
            with open(os.path.join(OUT, name), "wb") as fh:
                fh.write(raw)
            return {"status": "ok", "url": "/downloads/" + name, "filename": name,
                    "kind": "audio", "backend": "api"}
        except Exception as exc:
            return _procedural(prompt, cfg,
                               "AI backend error (%s) — used local procedural instead." % str(exc)[:160])
    except Exception as exc:
        return {"status": "error", "result": "Audio generation failed: %s" % str(exc)[:200]}
