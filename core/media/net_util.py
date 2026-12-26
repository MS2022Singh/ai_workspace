"""Shared local-first HTTP helpers for the media backends (probe/test)."""
import json, urllib.request, urllib.parse

_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")


def is_local(endpoint):
    host = (urllib.parse.urlparse(endpoint or "").hostname or "").lower()
    return host in _LOCAL_HOSTS


def _opener(bypass_proxy):
    if bypass_proxy:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def get_json(url, bypass_proxy=True, timeout=8):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with _opener(bypass_proxy).open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_raw(url, bypass_proxy=True, timeout=6):
    """Return the HTTP status code if the host answers at all (any code counts
    as 'reachable'). Raises only when the connection itself fails."""
    req = urllib.request.Request(url, method="GET")
    try:
        with _opener(bypass_proxy).open(req, timeout=timeout) as resp:
            return resp.getcode()
    except urllib.error.HTTPError as e:
        return e.code   # answered with an error status => still reachable
