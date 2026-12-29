"""agent-eyes CLI: the same jobs as the MCP server, for humans and scripts.

Usage:
    agent-eyes brief    https://example.com
    agent-eyes pricing  https://example.com
    agent-eyes compare  https://a.com https://b.com
    agent-eyes markdown https://example.com [--max-chars 20000]
    agent-eyes snapshot https://example.com/pricing
    agent-eyes diff     https://example.com/pricing
"""
import argparse
import json
import sys

from . import core


def main(argv=None):
    ap = argparse.ArgumentParser(prog="agent-eyes", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("brief", "pricing", "snapshot", "diff"):
        p = sub.add_parser(name); p.add_argument("url")
    p = sub.add_parser("compare"); p.add_argument("url_a"); p.add_argument("url_b")
    p = sub.add_parser("markdown"); p.add_argument("url")
    p.add_argument("--max-chars", type=int, default=20000)
    args = ap.parse_args(argv)

    client = core.default_client()
    try:
        if args.cmd == "brief":
            out = core.company_brief(client, args.url)
        elif args.cmd == "pricing":
            out = core.extract_pricing(client, args.url)
        elif args.cmd == "compare":
            out = core.compare_pricing(client, args.url_a, args.url_b)
        elif args.cmd == "markdown":
            out = core.page_to_markdown(client, args.url, args.max_chars)
        elif args.cmd == "snapshot":
            out = core.snapshot_page(client, args.url)
        else:
            out = core.diff_snapshot(client, args.url)
    except Exception as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}), file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
