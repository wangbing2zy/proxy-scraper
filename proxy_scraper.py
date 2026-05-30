#!/usr/bin/env python3
"""Proxy Scraper — Free proxy aggregator and validator.

Usage:
    python proxy_scraper.py [options]

Options:
    --type {http,socks5,all}   Proxy type to fetch (default: all)
    --timeout SECONDS          Validation timeout in seconds (default: 10)
    --concurrent NUM           Max concurrent validations (default: 100)
    --output {json,csv,both}   Output format (default: both)
    --min-speed MS             Minimum response time filter in ms (default: 0 = no filter)
    --sources                  Only show source statistics, skip validation
    -v, --verbose              Enable verbose/debug logging
    -h, --help                 Show this help message
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys

# Ensure project root is on sys.path so local modules are importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fetchers import fetch_all_proxies  # noqa: E402
from utils import (  # noqa: E402
    color,
    export_csv,
    export_json,
    print_banner,
    print_proxy_table,
    print_summary,
    timestamp_filename,
)
from validator import validate_proxies  # noqa: E402


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Free proxy aggregator and validator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  python proxy_scraper.py --type http --timeout 8\n"
               "  python proxy_scraper.py --type socks5 --output json\n"
               "  python proxy_scraper.py --sources\n"
               "  python proxy_scraper.py --min-speed 2000 --concurrent 50\n",
    )
    parser.add_argument(
        "--type",
        choices=["http", "socks5", "all"],
        default="all",
        help="Proxy type to fetch (default: all)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Validation timeout in seconds (default: 10)",
    )
    parser.add_argument(
        "--concurrent",
        type=int,
        default=100,
        help="Max concurrent validations (default: 100)",
    )
    parser.add_argument(
        "--output",
        choices=["json", "csv", "both"],
        default="both",
        help="Output format (default: both)",
    )
    parser.add_argument(
        "--min-speed",
        type=float,
        default=0.0,
        dest="min_speed",
        help="Minimum response time filter in ms (default: 0 = no filter)",
    )
    parser.add_argument(
        "--sources",
        action="store_true",
        help="Only show source statistics, skip validation",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose/debug logging",
    )
    return parser.parse_args()


async def run(args: argparse.Namespace) -> None:
    """Main async entry point."""
    print_banner()
    proxy_type = args.type
    timeout = args.timeout
    concurrent = args.concurrent
    output_fmt = args.output
    min_speed = args.min_speed
    sources_only = args.sources

    # ── Fetch proxies ────────────────────────────────────────────────
    print(color.bold("📡 Fetching proxies from sources..."))
    print()

    proxies = await fetch_all_proxies(proxy_type=proxy_type)

    # Compute source stats
    source_stats: dict[str, int] = {}
    for _ip, _port, _proto, source in proxies:
        source_stats[source] = source_stats.get(source, 0) + 1

    total_fetched = len(proxies)

    if sources_only:
        print_summary(total_fetched, 0, source_stats, proxy_type)
        print(color.green(f"  Total unique proxies collected: {total_fetched}"))
        return

    print_summary(total_fetched, 0, source_stats, proxy_type)

    if not proxies:
        print(color.yellow("  No proxies found. Try a different --type or check connectivity."))
        return

    # ── Validate proxies ─────────────────────────────────────────────
    print(color.bold("🔍 Validating proxies (this may take a while)..."))
    print()

    valid_proxies = await validate_proxies(
        proxies,
        timeout=timeout,
        concurrent=concurrent,
    )

    # Apply min-speed filter
    if min_speed > 0:
        valid_proxies = [p for p in valid_proxies if p.response_ms >= min_speed]

    total_valid = len(valid_proxies)

    # ── Display results ──────────────────────────────────────────────
    print()
    print_summary(total_fetched, total_valid, source_stats, proxy_type)
    print_proxy_table(valid_proxies)

    if not valid_proxies:
        print(color.yellow("  No valid proxies found after validation."))
        return

    # ── Export results ───────────────────────────────────────────────
    output_dir = os.path.dirname(os.path.abspath(__file__))

    if output_fmt in ("json", "both"):
        json_path = os.path.join(output_dir, timestamp_filename("proxies", "json"))
        export_json(valid_proxies, json_path)
        print(color.green(f"  ✅ JSON exported: {json_path}"))

    if output_fmt in ("csv", "both"):
        csv_path = os.path.join(output_dir, timestamp_filename("proxies", "csv"))
        export_csv(valid_proxies, csv_path)
        print(color.green(f"  ✅ CSV  exported: {csv_path}"))

    print()
    print(color.bold(f"  Done! {total_valid} working proxies found. 🎉"))


def main() -> None:
    """CLI entry point."""
    args = parse_args()

    # Configure logging
    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print(color.yellow("\n\n  Interrupted by user. Exiting."))
        sys.exit(1)


if __name__ == "__main__":
    main()
