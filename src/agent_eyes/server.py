"""agent-eyes MCP server.

Exposes finished jobs (not raw endpoints) as MCP tools, built on Firecrawl.
The official Firecrawl MCP server gives agents the primitives; this server
gives them the answers: a company brief, pricing tiers, a pricing
comparison, and page-change diffs.

Run:  FIRECRAWL_API_KEY=fc-... agent-eyes-mcp   (stdio transport)
"""
from mcp.server.fastmcp import FastMCP

from . import core

mcp = FastMCP("agent-eyes")


@mcp.tool()
def company_brief(url: str) -> dict:
    """Get a structured brief on the company behind a URL: name, one-liner,
    products or services, pricing, target customer, and contact emails.
    If the page states no pricing, the site's pricing page is discovered
    automatically and merged in. Fields the site does not state come back
    empty, never invented."""
    return core.company_brief(core.default_client(), url)


@mcp.tool()
def extract_pricing(url: str) -> dict:
    """Extract pricing tiers (name, verbatim price, features) for a company.
    Accepts a homepage or pricing page URL; discovers the pricing page
    automatically when given a homepage."""
    return core.extract_pricing(core.default_client(), url)


@mcp.tool()
def compare_pricing(url_a: str, url_b: str) -> dict:
    """Compare two companies' pricing side by side. Each side is the full
    extract_pricing result for that company's site."""
    return core.compare_pricing(core.default_client(), url_a, url_b)


@mcp.tool()
def page_to_markdown(url: str, max_chars: int = 20000) -> dict:
    """Fetch one page as clean markdown for reading or RAG ingestion.
    Markdown is truncated at max_chars; the total length is always reported."""
    return core.page_to_markdown(core.default_client(), url, max_chars)


@mcp.tool()
def snapshot_page(url: str) -> dict:
    """Save a local snapshot of a page's markdown. Reports whether the page
    changed since the previous snapshot of the same URL."""
    return core.snapshot_page(core.default_client(), url)


@mcp.tool()
def diff_snapshot(url: str) -> dict:
    """Diff a page's current markdown against its stored snapshot, then
    update the snapshot. Use snapshot_page first, or this tool takes the
    first snapshot itself. Ideal for watching pricing and changelog pages."""
    return core.diff_snapshot(core.default_client(), url)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
