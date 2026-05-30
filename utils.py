"""Utility functions for proxy scraper: output formatting, file export, ANSI colors."""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# ANSI color helpers
# ---------------------------------------------------------------------------

class Color:
    """Minimal ANSI color wrapper that auto-disables when output is not a TTY."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"

    def __init__(self, enabled: bool | None = None) -> None:
        if enabled is None:
            enabled = hasattr(sys.stdout, "isatty") and sys.stdout.isatty()
        self._enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        if not self._enabled:
            return text
        return f"{code}{text}{self.RESET}"

    def bold(self, text: str) -> str:
        return self._wrap(self.BOLD, text)

    def red(self, text: str) -> str:
        return self._wrap(self.RED, text)

    def green(self, text: str) -> str:
        return self._wrap(self.GREEN, text)

    def yellow(self, text: str) -> str:
        return self._wrap(self.YELLOW, text)

    def blue(self, text: str) -> str:
        return self._wrap(self.BLUE, text)

    def magenta(self, text: str) -> str:
        return self._wrap(self.MAGENTA, text)

    def cyan(self, text: str) -> str:
        return self._wrap(self.CYAN, text)

    def gray(self, text: str) -> str:
        return self._wrap(self.GRAY, text)


# Global color instance — respects TTY detection
color = Color()


# ---------------------------------------------------------------------------
# Data class for a validated proxy result
# ---------------------------------------------------------------------------

class ProxyResult:
    """Represents a single validated proxy with metadata."""

    __slots__ = ("ip", "port", "protocol", "response_ms", "source", "verified_at")

    def __init__(
        self,
        ip: str,
        port: int,
        protocol: str,
        response_ms: float,
        source: str,
        verified_at: str | None = None,
    ) -> None:
        self.ip = ip
        self.port = port
        self.protocol = protocol
        self.response_ms = response_ms
        self.source = source
        self.verified_at = verified_at or datetime.now(timezone.utc).isoformat()

    @property
    def address(self) -> str:
        return f"{self.ip}:{self.port}"

    def to_dict(self) -> dict:
        return {
            "ip": self.ip,
            "port": self.port,
            "address": self.address,
            "protocol": self.protocol,
            "response_ms": round(self.response_ms, 1),
            "source": self.source,
            "verified_at": self.verified_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProxyResult":
        return cls(
            ip=data["ip"],
            port=int(data["port"]),
            protocol=data["protocol"],
            response_ms=float(data["response_ms"]),
            source=data["source"],
            verified_at=data.get("verified_at"),
        )


# ---------------------------------------------------------------------------
# Console output helpers
# ---------------------------------------------------------------------------

PROTOCOL_COLORS = {
    "http": color.green,
    "https": color.cyan,
    "socks4": color.yellow,
    "socks5": color.magenta,
}


def print_banner() -> None:
    """Print a stylish banner."""
    banner = r"""
╔══════════════════════════════════════════════╗
║         🔍  Proxy Scraper v1.0.0  🔍        ║
║     Free Proxy Aggregator & Validator        ║
╚══════════════════════════════════════════════╝
"""
    print(color.bold(banner))


def print_summary(
    total_fetched: int,
    total_valid: int,
    sources: dict[str, int],
    proxy_type: str = "all",
) -> None:
    """Print a summary of scraping results."""
    print()
    print(color.bold("━" * 50))
    print(color.bold("  SCRAPING SUMMARY"))
    print(color.bold("━" * 50))
    print(f"  Proxy type filter : {color.cyan(proxy_type)}")
    print(f"  Total fetched     : {color.yellow(str(total_fetched))}")
    print(f"  Total valid       : {color.green(str(total_valid))}")
    if total_fetched > 0:
        ratio = total_valid / total_fetched * 100
        print(f"  Success rate      : {color.green(f'{ratio:.1f}%') if ratio > 30 else color.red(f'{ratio:.1f}%')}")
    print()
    print(color.bold("  Sources:"))
    for name, count in sorted(sources.items(), key=lambda x: x[1], reverse=True):
        bar = "█" * min(count, 40)
        print(f"    {color.blue(name):<25} {color.green(str(count)):>5}  {color.gray(bar)}")
    print(color.bold("━" * 50))
    print()


def print_proxy_table(proxies: list[ProxyResult], limit: int = 20) -> None:
    """Print a formatted table of proxy results."""
    if not proxies:
        print(color.yellow("  No valid proxies found."))
        return

    print(color.bold(f"  Top {min(limit, len(proxies))} proxies by response time:"))
    print()
    print(f"  {'#':<4} {'Address':<22} {'Protocol':<10} {'Response':<12} {'Source'}")
    print(f"  {'─'*4} {'─'*22} {'─'*10} {'─'*12} {'─'*20}")

    for idx, p in enumerate(proxies[:limit], 1):
        proto_color = PROTOCOL_COLORS.get(p.protocol, str)
        resp_str = f"{p.response_ms:.0f}ms"
        if p.response_ms < 1000:
            resp_colored = color.green(resp_str)
        elif p.response_ms < 2500:
            resp_colored = color.yellow(resp_str)
        else:
            resp_colored = color.red(resp_str)

        print(
            f"  {color.gray(str(idx)):<4} "
            f"{p.address:<22} "
            f"{proto_color(p.protocol):<10} "
            f"{resp_colored:<12} "
            f"{color.gray(p.source)}"
        )
    print()


def print_progress(current: int, total: int, valid: int) -> None:
    """Print a single-line progress indicator."""
    pct = current / total * 100 if total > 0 else 0
    bar_len = 30
    filled = int(bar_len * current / total) if total > 0 else 0
    bar = "█" * filled + "░" * (bar_len - filled)
    sys.stdout.write(
        f"\r  Validating: [{color.green(bar)}] "
        f"{pct:5.1f}%  {current}/{total}  "
        f"Valid: {color.green(str(valid))}   "
    )
    sys.stdout.flush()
    if current == total:
        print()


# ---------------------------------------------------------------------------
# File export helpers
# ---------------------------------------------------------------------------

def export_json(proxies: list[ProxyResult], filepath: str) -> str:
    """Export proxy list to a JSON file. Returns the file path."""
    data = [p.to_dict() for p in proxies]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return filepath


def export_csv(proxies: list[ProxyResult], filepath: str) -> str:
    """Export proxy list to a CSV file. Returns the file path."""
    fieldnames = ["ip", "port", "address", "protocol", "response_ms", "source", "verified_at"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for p in proxies:
            writer.writerow(p.to_dict())
    return filepath


def timestamp_filename(base: str, ext: str) -> str:
    """Generate a filename with a timestamp, e.g. proxies_20260526_073000.json."""
    now = datetime.now()
    ts = now.strftime("%Y%m%d_%H%M%S")
    return f"{base}_{ts}.{ext}"
