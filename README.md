# agent-eyes-mcp

Finished Firecrawl jobs for AI agents, as an MCP server and a CLI.

The official Firecrawl MCP server exposes the raw API: scrape, search, map,
crawl, extract. That is the right primitives layer, but agents usually want
finished answers, not primitives. "What does this company charge?" is three
steps with the raw API (find the pricing page, pick a schema, extract).
agent-eyes makes it one tool call.

Built on the [Firecrawl](https://firecrawl.dev) API.

## Tools

| Tool | What it does |
| --- | --- |
| `company_brief(url)` | Structured brief on the company behind a URL: name, one-liner, products, pricing, target customer, contact emails. If the page states no pricing, the pricing page is discovered automatically and merged in. |
| `extract_pricing(url)` | Pricing tiers (name, verbatim price, features). Accepts a homepage or a pricing page; discovers the pricing page for you. |
| `compare_pricing(url_a, url_b)` | Two companies' pricing, side by side, in one call. The competitive-intel job, as a deterministic tool. |
| `page_to_markdown(url, max_chars)` | One page as clean markdown, for reading or RAG ingestion. |
| `snapshot_page(url)` | Save a local snapshot of a page's markdown; reports whether it changed since the last snapshot. |
| `diff_snapshot(url)` | Diff a page's current markdown against its stored snapshot, then update the snapshot. Watch pricing and changelog pages without a hosted monitor. |

Extraction is honest by construction: the prompts forbid invention, fields a
page does not state come back empty, and prices are returned verbatim.

## Setup

You need a Firecrawl API key (free tier available at firecrawl.dev):

```bash
export FIRECRAWL_API_KEY=fc-...
```

Install:

```bash
pip install agent-eyes-mcp
```

Or from source:

```bash
git clone https://github.com/CloudCorpRecords/agent-eyes-mcp
cd agent-eyes-mcp
pip install .
```

## Use it as an MCP server

Add to your MCP client config (Claude Code, Cursor, and others):

```json
{
  "mcpServers": {
    "agent-eyes": {
      "command": "agent-eyes-mcp",
      "env": { "FIRECRAWL_API_KEY": "fc-..." }
    }
  }
}
```

Claude Code one-liner:

```bash
claude mcp add agent-eyes -e FIRECRAWL_API_KEY=fc-... -- agent-eyes-mcp
```

## Use it as a CLI

```bash
agent-eyes brief    https://firecrawl.dev
agent-eyes pricing  https://firecrawl.dev
agent-eyes compare  https://firecrawl.dev https://example.com
agent-eyes markdown https://firecrawl.dev/pricing --max-chars 20000
agent-eyes snapshot https://firecrawl.dev/pricing
agent-eyes diff     https://firecrawl.dev/pricing
```

Snapshots live in `~/.agent-eyes/snapshots/` (override with
`AGENT_EYES_SNAPSHOT_DIR`).

## Real examples

Captured live on December 29, 2026, through the MCP server.

### company_brief on https://firecrawl.dev

```json
{
  "url": "https://firecrawl.dev",
  "title": "Firecrawl | Knowledge Infrastructure for AI Agents",
  "markdown_chars": 61428,
  "brief": {
    "company_name": "Firecrawl",
    "one_liner": "Firecrawl is the knowledge infrastructure to make your agents smarter.",
    "products_or_services": [
      "Search: Find information across the web",
      "Scrape: Clean data from any page",
      "Interact: Click, navigate, operate pages",
      "Agent: Autonomous data gathering"
    ],
    "pricing": [
      "1,000 free credits every month",
      "Hobby plan: 2,500 credits",
      "Standard plan: 3,500 credits",
      "Growth plan: 4,000 credits",
      "Scale plan: 5,000 credits"
    ],
    "target_customer": "Any organization needing live web data for applications like market research, lead enrichment, and competitive intelligence.",
    "contact_emails": [
      "help@firecrawl.com"
    ]
  },
  "pricing_source_url": null
}
```

### extract_pricing on https://firecrawl.dev

The pricing page was discovered automatically
(`pricing_url: https://www.firecrawl.dev/pricing`, `pricing_page_discovered: true`):

| Tier | Price | Features (first 3) |
| --- | --- | --- |
| Free Plan | $0/month | 500 searches or 1,000 pages scraped; 2 concurrent requests; Low rate limits |
| Hobby | $16/month | 7,500 searches or 15,000 pages scraped; 5 concurrent requests; Basic support |
| Standard Recommended | $83/month | 50,000 searches or 100,000 pages scraped; 25 concurrent requests; Standard support |
| Growth | $333/month | 250,000 searches or 500,000 pages scraped; 50 concurrent requests; Priority support |
| Scale | $599/month | 500,000 searches or 1,000,000 pages scraped; 100 concurrent requests; Priority support |
| Enterprise | Custom | Custom credits; Custom concurrent requests; Dedicated support & SLA |

Full JSON: [examples/pricing-firecrawl.json](examples/pricing-firecrawl.json)

### snapshot_page and diff_snapshot on https://firecrawl.dev/pricing

```json
{
  "url": "https://firecrawl.dev/pricing",
  "saved_at": "2026-12-29T18:58:50Z",
  "sha256": "f2699a730b56dbbf9dd85f2f957b988a45fc43aeabc22a7497be6a20d88ca1d5",
  "markdown_chars": 18112,
  "changed_since_previous": false,
  "first_snapshot": true
}
```

```json
{
  "url": "https://firecrawl.dev/pricing",
  "status": "unchanged",
  "diff_lines": 0,
  "diff_truncated": false,
  "diff": ""
}
```

When a page has changed, `diff_snapshot` returns the unified diff of the
markdown instead of an empty one, so an agent can read exactly what moved.

## How it works

- Briefs and pricing use one Firecrawl `/scrape` call with `markdown` and
  schema-shaped `json` formats, so the page text and the structured answer
  come back together.
- Pricing discovery uses `/map`: links are ranked so the canonical
  `/pricing` page wins over blog posts and `.md` mirrors.
- Snapshots are plain markdown files with a SHA-256 sidecar; diffs are
  standard unified diffs from Python's `difflib`.

## Relationship to the official Firecrawl MCP server

Use the official server (firecrawl/firecrawl-mcp-server) for raw endpoints:
search, crawl, batch scrape, interact, monitors. Use agent-eyes when the
agent needs the finished job in one call. They compose fine side by side.

## License

MIT. See [LICENSE](LICENSE).

Built by Rene Turcios (CloudCorpRecords).
