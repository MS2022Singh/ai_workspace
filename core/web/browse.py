"""
AI Workspace OS - Web Browsing (privacy-hardened, permission-gated)
===================================================================
Optional web grounding for better, sourced answers. This module makes the
ONLY outbound web requests in the app; it is invoked exclusively behind the
user's `network` permission (enforced by the API layer in main.py). When that
permission is off, these functions are never called, so the app stays fully
local by default.

Privacy & anti-leak guarantees (the user's explicit requirement):
  * No cookies, no referer, no auth headers, no system proxy. A generic
    User-Agent only - never the user's name, email, OS or machine identity.
  * Only the search query / target URL leaves the machine - never the
    conversation, files, or system info.
  * SSRF guard: refuses non-public targets (loopback / private / link-local /
    unique-local / reserved / multicast / cloud-metadata) and any non-http(s)
    scheme, and RE-VALIDATES every redirect hop. This stops the web feature
    from being steered into the user's own localhost services (its Ollama,
    router admin, cloud metadata at 169.254.169.254, LAN hosts).
  * Bounded: capped results, bytes per page, redirect hops, and timeout.
  * Transparent: returns sources so answers can cite and stay grounded.

Config (all optional, all privacy-neutral):
  AIWS_WEB_SEARCH     "duckduckgo" (default, no key/account) | "searxng" | "none"
  AIWS_SEARXNG_URL    base URL of a self-hosted SearXNG (max privacy)
  AIWS_WEB_RESULTS    max results to consider (default 5)
  AIWS_WEB_MAX_BYTES  max bytes read per page (default 1500000)
  AIWS_WEB_TIMEOUT    per-request timeout seconds (default 15)
  AIWS_WEB_UA         override the generic User-Agent
"""

import os
import re
import json
import socket
import ipaddress
import urllib.request
import urllib.error
from urllib.parse import urlparse, urljoin, urlencode, parse_qs, unquote


def _int_env(name, default):
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


USER_AGENT = os.environ.get("AIWS_WEB_UA", "AIWorkspace/1.0 (+local; privacy-respecting)")
SEARCH_BACKEND = os.environ.get("AIWS_WEB_SEARCH", "duckduckgo").strip().lower()
SEARXNG_URL = os.environ.get("AIWS_SEARXNG_URL", "").rstrip("/")
MAX_RESULTS = _int_env("AIWS_WEB_RESULTS", 5)
MAX_BYTES = _int_env("AIWS_WEB_MAX_BYTES", 1500000)
TIMEOUT = _int_env("AIWS_WEB_TIMEOUT", 15)
MAX_REDIRECTS = 3

_BLOCKED_HOSTNAMES = {"localhost", "ip6-localhost", "metadata",
                      "metadata.google.internal"}


# ---------------------------------------------------------------------------
# SSRF / privacy guard
# ---------------------------------------------------------------------------

def _host_is_public(host):
    """True only if every resolved address of `host` is a public internet IP."""
    if not host:
        return False
    h = host.strip().lower().rstrip(".")
    if h in _BLOCKED_HOSTNAMES:
        return False
    # If host is an IP literal, check it directly (no DNS).
    literal = h.strip("[]")
    try:
        addrs = [ipaddress.ip_address(literal)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(h, None)
        except Exception:
            return False
        addrs = []
        for info in infos:
            ip = info[4][0].split("%")[0]
            try:
                addrs.append(ipaddress.ip_address(ip))
            except ValueError:
                return False
        if not addrs:
            return False
    for addr in addrs:
        if (addr.is_private or addr.is_loopback or addr.is_link_local
                or addr.is_multicast or addr.is_reserved or addr.is_unspecified):
            return False
    return True


def _url_is_allowed(url):
    """http(s) scheme + public host only."""
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme not in ("http", "https"):
        return False
    return _host_is_public(p.hostname)


class _NoAutoRedirect(urllib.request.HTTPRedirectHandler):
    """Turn redirects into HTTPError so we can re-validate each hop ourselves."""

    def http_error_301(self, req, fp, code, msg, headers):
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)

    http_error_302 = http_error_303 = http_error_307 = http_error_308 = http_error_301


def _open(url):
    """Privacy-hardened GET. Validates the URL and every redirect hop.
    Returns (final_url, content_type, text). Raises on blocked/failed fetch."""
    current = url
    hops = 0
    while True:
        if not _url_is_allowed(current):
            raise ValueError("blocked or non-public URL: %s" % current)
        req = urllib.request.Request(current, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en",
        })
        opener = urllib.request.build_opener(
            _NoAutoRedirect(), urllib.request.ProxyHandler({}))
        try:
            resp = opener.open(req, timeout=TIMEOUT)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and hops < MAX_REDIRECTS:
                loc = e.headers.get("Location")
                if not loc:
                    raise
                current = urljoin(current, loc)
                hops += 1
                continue
            raise
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read(MAX_BYTES + 1)[:MAX_BYTES]
        charset = "utf-8"
        m = re.search(r"charset=([\w\-]+)", ctype, re.I)
        if m:
            charset = m.group(1)
        return resp.geturl(), ctype, raw.decode(charset, errors="replace")


# ---------------------------------------------------------------------------
# Search backends (no API key, no account)
# ---------------------------------------------------------------------------

def _strip_tags(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()


def _ddg_unwrap(href):
    """DuckDuckGo wraps result links as //duckduckgo.com/l/?uddg=<url>."""
    if href.startswith("//"):
        href = "https:" + href
    p = urlparse(href)
    if "duckduckgo.com" in (p.netloc or "") and p.path.startswith("/l/"):
        q = parse_qs(p.query)
        if "uddg" in q:
            return unquote(q["uddg"][0])
    return href


def _search_duckduckgo(query, k):
    _, _, html = _open("https://html.duckduckgo.com/html/?" + urlencode({"q": query}))
    out = []
    for m in re.finditer(
            r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
            html, re.S | re.I):
        url = _ddg_unwrap(m.group(1))
        if url and _url_is_allowed(url):
            out.append({"title": _strip_tags(m.group(2)), "url": url, "snippet": ""})
        if len(out) >= k:
            break
    return out


def _search_searxng(query, k):
    if not SEARXNG_URL:
        return []
    _, _, body = _open(SEARXNG_URL + "/search?" + urlencode({"q": query, "format": "json"}))
    out = []
    for r in json.loads(body).get("results", []):
        url = r.get("url")
        if url and _url_is_allowed(url):
            out.append({"title": r.get("title", ""), "url": url,
                        "snippet": r.get("content", "")})
        if len(out) >= k:
            break
    return out


def search(query, k=None):
    """Return [{title, url, snippet}, ...] from the configured backend. Never raises."""
    k = k or MAX_RESULTS
    if not query or not query.strip() or SEARCH_BACKEND == "none":
        return []
    try:
        if SEARCH_BACKEND == "searxng":
            return _search_searxng(query, k)
        return _search_duckduckgo(query, k)
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Fetch + main-content extraction
# ---------------------------------------------------------------------------

def _extract_title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    return _strip_tags(m.group(1)) if m else ""


def extract_text(html):
    """Main readable text. Uses trafilatura if present, then bs4, then a crude strip."""
    try:
        import trafilatura
        txt = trafilatura.extract(html, include_comments=False, include_tables=False)
        if txt and txt.strip():
            return txt.strip()
    except Exception:
        pass
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
            tag.decompose()
        chunks = [t.get_text(" ", strip=True)
                  for t in soup.find_all(["p", "h1", "h2", "h3", "li"])]
        txt = "\n".join(c for c in chunks if c)
        if txt.strip():
            return txt.strip()
        if soup.body:
            return soup.body.get_text(" ", strip=True)
    except Exception:
        pass
    return _strip_tags(html)


def fetch_clean(url, max_chars=1500):
    """Fetch one URL and return {url, ok, error, title, text}. Never raises."""
    if not _url_is_allowed(url):
        return {"url": url, "ok": False, "error": "blocked or non-public URL",
                "title": "", "text": ""}
    try:
        final, ctype, body = _open(url)
    except Exception as e:
        return {"url": url, "ok": False, "error": str(e), "title": "", "text": ""}
    if "json" in ctype.lower():
        return {"url": final, "ok": True, "error": "", "title": final,
                "text": body[:max_chars]}
    return {"url": final, "ok": True, "error": "",
            "title": _extract_title(body) or final,
            "text": extract_text(body)[:max_chars]}


# ---------------------------------------------------------------------------
# Grounded context assembly
# ---------------------------------------------------------------------------

def gather_context(query, k=None, per_page_chars=1500, total_chars=6000):
    """Search -> fetch top results -> clean -> bounded, numbered context block
    with a matching sources list for citation. Never raises."""
    k = k or MAX_RESULTS
    hits = search(query, k)
    parts, sources, used = [], [], 0
    for h in hits:
        doc = fetch_clean(h["url"], max_chars=per_page_chars)
        if not doc["ok"] or not doc["text"].strip():
            continue
        remaining = total_chars - used
        if remaining <= 0:
            break
        snippet = doc["text"][:remaining]
        n = len(sources) + 1
        parts.append("[%d] %s (%s)\n%s" % (n, doc["title"], doc["url"], snippet))
        sources.append({"n": n, "title": doc["title"], "url": doc["url"]})
        used += len(snippet)
    return {"context": "\n\n".join(parts), "sources": sources,
            "query": query, "backend": SEARCH_BACKEND, "found": len(hits)}
