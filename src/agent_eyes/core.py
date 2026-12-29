"""Core jobs for agent-eyes-mcp.

Opinionated, finished jobs on top of the Firecrawl API. The official
Firecrawl MCP server exposes the raw endpoints; this module wraps the
multi-step jobs agents actually ask for (a company brief, pricing,
a pricing comparison, a page-change diff) into single calls.
"""
import difflib
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

BASE = "https://api.firecrawl.dev/v2"

BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "company_name": {"type": "string"},
        "one_liner": {"type": "string",
                      "description": "What the company does, in one sentence, from the page itself"},
        "products_or_services": {"type": "array", "items": {"type": "string"}},
        "pricing": {"type": "array", "items": {"type": "string"},
                    "description": "Pricing tiers or prices stated on the page, verbatim where possible"},
        "target_customer": {"type": "string"},
        "contact_emails": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["company_name", "one_liner"],
}

PRICING_SCHEMA = {
    "type": "object",
    "properties": {
        "tiers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "price": {"type": "string",
                              "description": "Price exactly as stated, e.g. '$16/month billed yearly' or 'Custom'"},
                    "features": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "price"],
            },
        },
        "notes": {"type": "string",
                  "description": "Anything pricing-relevant that does not fit a tier, e.g. free trial terms. Empty if none."},
    },
    "required": ["tiers"],
}

BRIEF_PROMPT = ("Extract the company brief exactly as stated on the page. "
                "Do not invent pricing or features that are not on the page.")
PRICING_PROMPT = ("Extract every pricing tier exactly as stated on the page, "
                  "with prices verbatim. Do not invent tiers, prices, or features.")


class FirecrawlClient:
    """Minimal Firecrawl v2 client. Pass post= to inject a transport (tests)."""

    def __init__(self, api_key=None, base=BASE, post=None):
        self.api_key = api_key
        self.base = base.rstrip("/")
        self._post_override = post

    def post(self, path, payload):
        if self._post_override is not None:
            return self._post_override(path, payload)
        if not self.api_key:
            raise RuntimeError(
                "FIRECRAWL_API_KEY is not set. Get a key at https://firecrawl.dev "
                "and export FIRECRAWL_API_KEY=fc-...")
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}",
                     "User-Agent": "agent-eyes-mcp/0.1"},
            method="POST")
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode())

    def scrape(self, url, formats):
        res = self.post("/scrape", {"url": url, "formats": formats,
                                    "onlyMainContent": True, "timeout": 60000})
        if not res.get("success"):
            raise RuntimeError(f"Firecrawl scrape failed for {url}: {res.get('error', 'unknown error')}")
        return res.get("data", {})

    def map(self, url):
        res = self.post("/map", {"url": url})
        if not res.get("success"):
            return []
        links = res.get("links")
        if links is None:
            links = res.get("data", {}).get("links", [])
        urls = []
        for link in links or []:
            if isinstance(link, str):
                urls.append(link)
            elif isinstance(link, dict) and link.get("url"):
                urls.append(link["url"])
        return urls


def default_client():
    return FirecrawlClient(api_key=os.environ.get("FIRECRAWL_API_KEY"))


def _json_scrape(client, url, schema, prompt):
    data = client.scrape(url, ["markdown", {"type": "json", "prompt": prompt, "schema": schema}])
    return data, data.get("json") or {}


def find_pricing_url(client, url):
    """Use /map to find the site's pricing page. Returns a URL or None."""
    links = client.map(url)
    candidates = [l for l in links
                  if "pricing" in l.lower() and not l.lower().split("?")[0].endswith(".md")]
    if not candidates:
        return None

    def rank(u):
        path = u.lower().split("?")[0].rstrip("/")
        exact = 0 if path.endswith("/pricing") else 1
        return (exact, len(u), u)

    candidates.sort(key=rank)
    return candidates[0]


def company_brief(client, url):
    """One-call company brief. If the page states no pricing, the pricing
    page is discovered via /map and merged in."""
    data, brief = _json_scrape(client, url, BRIEF_SCHEMA, BRIEF_PROMPT)
    pricing_source = None
    if not brief.get("pricing"):
        pricing_url = find_pricing_url(client, url)
        if pricing_url and pricing_url.rstrip("/") != url.rstrip("/"):
            _, pdata = _json_scrape(client, pricing_url, BRIEF_SCHEMA, BRIEF_PROMPT)
            if pdata.get("pricing"):
                brief["pricing"] = pdata["pricing"]
                pricing_source = pricing_url
    return {
        "url": url,
        "title": data.get("metadata", {}).get("title"),
        "markdown_chars": len(data.get("markdown", "")),
        "brief": brief,
        "pricing_source_url": pricing_source,
    }


def extract_pricing(client, url):
    """Pricing tiers for a site. Accepts a homepage or a pricing page URL;
    discovers the pricing page via /map when the URL does not name one."""
    target = url
    discovered = False
    if "pricing" not in url.lower():
        found = find_pricing_url(client, url)
        if found:
            target, discovered = found, True
    data, out = _json_scrape(client, target, PRICING_SCHEMA, PRICING_PROMPT)
    tiers = [t for t in out.get("tiers", [])
             if (t.get("name") or "").strip() or (t.get("price") or "").strip()]
    return {
        "url": url,
        "pricing_url": target,
        "pricing_page_discovered": discovered,
        "tiers": tiers,
        "notes": out.get("notes", ""),
    }


def compare_pricing(client, url_a, url_b):
    """Side-by-side pricing extraction for two companies."""
    return {
        "a": extract_pricing(client, url_a),
        "b": extract_pricing(client, url_b),
    }


def page_to_markdown(client, url, max_chars=20000):
    data = client.scrape(url, ["markdown"])
    md = data.get("markdown", "")
    return {
        "url": url,
        "title": data.get("metadata", {}).get("title"),
        "markdown_chars": len(md),
        "truncated": len(md) > max_chars,
        "markdown": md[:max_chars],
    }


def snapshot_dir():
    d = Path(os.environ.get("AGENT_EYES_SNAPSHOT_DIR",
                            Path.home() / ".agent-eyes" / "snapshots"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(url):
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def snapshot_page(client, url):
    """Save the page's markdown as the current snapshot. Reports whether it
    differs from the previous snapshot, if one exists."""
    data = client.scrape(url, ["markdown"])
    md = data.get("markdown", "")
    d = snapshot_dir()
    md_path = d / f"{_slug(url)}.md"
    meta_path = d / f"{_slug(url)}.json"
    previous_hash = None
    if meta_path.exists():
        previous_hash = json.loads(meta_path.read_text()).get("sha256")
    digest = hashlib.sha256(md.encode()).hexdigest()
    meta = {"url": url, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "sha256": digest, "markdown_chars": len(md)}
    md_path.write_text(md)
    meta_path.write_text(json.dumps(meta, indent=2))
    return {**meta, "changed_since_previous": (previous_hash is not None and previous_hash != digest),
            "first_snapshot": previous_hash is None}


def diff_snapshot(client, url, max_diff_lines=200):
    """Scrape the page now and diff its markdown against the stored snapshot,
    then update the snapshot. First call for a URL just takes the snapshot."""
    d = snapshot_dir()
    md_path = d / f"{_slug(url)}.md"
    if not md_path.exists():
        snap = snapshot_page(client, url)
        return {"url": url, "status": "no_previous_snapshot", "snapshot": snap}
    old = md_path.read_text().splitlines()
    data = client.scrape(url, ["markdown"])
    new_md = data.get("markdown", "")
    new = new_md.splitlines()
    diff = list(difflib.unified_diff(old, new, fromfile="previous snapshot",
                                     tofile="current page", lineterm=""))
    changed = len(diff) > 0
    snapshot_page(client, url)
    return {"url": url, "status": "changed" if changed else "unchanged",
            "diff_lines": len(diff), "diff_truncated": len(diff) > max_diff_lines,
            "diff": "\n".join(diff[:max_diff_lines])}
