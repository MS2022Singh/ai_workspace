"""Free, no-key research sources (network-gated by the caller).

Pulls real citations from arXiv and Europe PMC — both free, keyless, long-stable
public APIs. Used by Research mode to ground reports in genuine references.
Nothing here runs unless the caller has confirmed Network permission. Every
fetch is best-effort: on any failure it returns what it has, never raises.
"""
import urllib.parse
import xml.etree.ElementTree as ET

import requests

_UA = {"User-Agent": "AI-Workspace-OS (local research agent)"}
_TIMEOUT = 12


def _arxiv(query, limit):
    url = ("http://export.arxiv.org/api/query?search_query=all:%s&start=0&max_results=%d"
           % (urllib.parse.quote(query), limit))
    r = requests.get(url, timeout=_TIMEOUT, headers=_UA)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(r.text)
    out = []
    for e in root.findall("a:entry", ns):
        title = (e.findtext("a:title", default="", namespaces=ns) or "").strip().replace("\n", " ")
        link = (e.findtext("a:id", default="", namespaces=ns) or "").strip()
        summ = (e.findtext("a:summary", default="", namespaces=ns) or "").strip().replace("\n", " ")
        if title:
            out.append({"title": title, "url": link, "summary": summ[:300], "src": "arXiv"})
    return out


def _epmc(query, limit):
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=%s&format=json&pageSize=%d"
           % (urllib.parse.quote(query), limit))
    r = requests.get(url, timeout=_TIMEOUT, headers=_UA)
    data = r.json()
    out = []
    for it in (data.get("resultList", {}).get("result") or []):
        title = (it.get("title") or "").strip()
        src, pid = it.get("source"), it.get("id")
        if src and pid:
            link = "https://europepmc.org/article/%s/%s" % (src, pid)
        elif it.get("doi"):
            link = "https://doi.org/%s" % it["doi"]
        else:
            link = ""
        if title:
            meta = " · ".join(x for x in [(it.get("authorString") or "")[:80], str(it.get("pubYear") or "")] if x)
            out.append({"title": title, "url": link, "summary": meta, "src": "Europe PMC"})
    return out


def fetch_sources(query, limit=4):
    """Return a merged list of {title, url, summary, src}. Best-effort; [] on failure."""
    query = (query or "").strip()
    if not query:
        return []
    out = []
    for fn in (_arxiv, _epmc):
        try:
            out.extend(fn(query, limit))
        except Exception:
            pass
    return out[: limit * 2]
