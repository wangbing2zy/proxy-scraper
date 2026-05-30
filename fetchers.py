"""Proxy fetchers: scraping logic for multiple free proxy sources.

Each fetcher function returns a list of (ip, port, protocol, source_name) tuples.
All fetchers are async and handle their own errors gracefully.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Common timeout for fetching source pages (seconds)
_FETCH_TIMEOUT = 30

# User-Agent to avoid basic blocks
_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

_HEADERS = {"User-Agent": _USER_AGENT}

# Regex for matching ip:port patterns
_IP_PORT_RE = re.compile(
    r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\s*[:\s]\s*(\d{1,5})"
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _parse_plain_text(text: str, protocol: str, source: str) -> list[tuple[str, int, str, str]]:
    """Parse plain text ip:port lines."""
    results: list[tuple[str, int, str, str]] = []
    for line in text.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = _IP_PORT_RE.search(line)
        if match:
            ip = match.group(1)
            port = int(match.group(2))
            if 1 <= port <= 65535:
                results.append((ip, port, protocol, source))
    return results


async def _fetch_text(session: aiohttp.ClientSession, url: str) -> str | None:
    """Fetch URL and return response text, or None on failure."""
    try:
        async with session.get(url, headers=_HEADERS, timeout=aiohttp.ClientTimeout(total=_FETCH_TIMEOUT)) as resp:
            if resp.status == 200:
                return await resp.text()
            logger.debug("GET %s returned status %d", url, resp.status)
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        logger.debug("GET %s failed: %s", url, exc)
    return None


# ---------------------------------------------------------------------------
# Individual fetchers
# ---------------------------------------------------------------------------

async def fetch_proxyscrape_api_http(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch HTTP proxies from ProxyScrape API."""
    url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "http", "proxyscrape-api-http")


async def fetch_proxyscrape_api_socks5(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch SOCKS5 proxies from ProxyScrape API."""
    url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks5&timeout=10000&country=all&ssl=all&anonymity=all"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "socks5", "proxyscrape-api-socks5")


async def fetch_proxyscrape_api_socks4(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch SOCKS4 proxies from ProxyScrape API."""
    url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks4&timeout=10000&country=all&ssl=all&anonymity=all"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "socks4", "proxyscrape-api-socks4")


async def fetch_speedx_http(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch HTTP proxies from TheSpeedX GitHub list."""
    url = "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "http", "speedx-http")


async def fetch_speedx_socks5(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch SOCKS5 proxies from TheSpeedX GitHub list."""
    url = "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "socks5", "speedx-socks5")


async def fetch_speedx_socks4(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch SOCKS4 proxies from TheSpeedX GitHub list."""
    url = "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "socks4", "speedx-socks4")


async def fetch_clarketm(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch proxies from clarketm proxy-list on GitHub."""
    url = "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "http", "clarketm")


async def fetch_monosans_http(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch HTTP proxies from monosans proxy list on GitHub."""
    url = "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "http", "monosans-http")


async def fetch_monosans_socks5(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch SOCKS5 proxies from monosans proxy list on GitHub."""
    url = "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_plain_text(text, "socks5", "monosans-socks5")


async def fetch_hookzof_http(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch HTTP proxies from hookzof GitHub list."""
    url = "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt"
    text = await _fetch_text(session, url)
    if not text:
        return []
    # This source lists socks5 proxies in ip:port format
    return _parse_plain_text(text, "socks5", "hookzof-socks5")


async def fetch_free_proxy_list_net(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Scrape proxies from free-proxy-list.net (HTML table)."""
    url = "https://free-proxy-list.net/"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_html_table(text, "free-proxy-list-net")


async def fetch_sslproxies(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Scrape HTTPS proxies from sslproxies.org (HTML table)."""
    url = "https://www.sslproxies.org/"
    text = await _fetch_text(session, url)
    if not text:
        return []
    proxies = _parse_html_table(text, "sslproxies")
    # Mark as https since this is the SSL proxies list
    return [(ip, port, "https", src) for ip, port, _, src in proxies]


async def fetch_socks_proxy_net(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Scrape SOCKS proxies from socks-proxy.net (HTML table)."""
    url = "https://www.socks-proxy.net/"
    text = await _fetch_text(session, url)
    if not text:
        return []
    proxies = _parse_html_table(text, "socks-proxy-net")
    # This site provides SOCKS4/5 proxies — default to socks5
    return [(ip, port, "socks5", src) for ip, port, _, src in proxies]


async def fetch_proxyscrape_website(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Scrape proxies from proxyscrape.com website (HTML)."""
    url = "https://www.proxyscrape.com/free-proxy-list"
    text = await _fetch_text(session, url)
    if not text:
        return []
    return _parse_html_table(text, "proxyscrape-web")


async def fetch_proxy_list_download(session: aiohttp.ClientSession) -> list[tuple[str, int, str, str]]:
    """Fetch proxies from proxy-list.download."""
    results: list[tuple[str, int, str, str]] = []
    for protocol, label in [("http", "http"), ("socks5", "socks5")]:
        url = f"https://www.proxy-list.download/api/v2/get?l=en&t={protocol}"
        text = await _fetch_text(session, url)
        if not text:
            continue
        try:
            data = json.loads(text)
            # The API returns a JSON with "LISTA" key containing proxy strings
            proxy_list = data.get("LISTA", [])
            for entry in proxy_list:
                if isinstance(entry, dict):
                    addr = entry.get("PROXY_IP", "") + ":" + entry.get("PROXY_PORT", "")
                elif isinstance(entry, str):
                    addr = entry
                else:
                    continue
                match = _IP_PORT_RE.search(addr)
                if match:
                    ip = match.group(1)
                    port = int(match.group(2))
                    if 1 <= port <= 65535:
                        results.append((ip, port, protocol, f"proxy-list-download-{label}"))
        except (json.JSONDecodeError, KeyError, TypeError):
            # Fallback: try plain text parsing
            results.extend(_parse_plain_text(text, protocol, f"proxy-list-download-{label}"))
    return results


# ---------------------------------------------------------------------------
# HTML table parser
# ---------------------------------------------------------------------------

def _parse_html_table(html: str, source: str) -> list[tuple[str, int, str, str]]:
    """Parse proxy IP:port from an HTML table (common format on proxy list sites)."""
    results: list[tuple[str, int, str, str]] = []
    try:
        soup = BeautifulSoup(html, "html.parser")
        table = soup.find("table", id="proxylisttable")
        if table is None:
            # Fallback: find any table with proxy-like content
            tables = soup.find_all("table")
            for t in tables:
                rows = t.find_all("tr")
                for row in rows:
                    cols = row.find_all("td")
                    if len(cols) >= 2:
                        ip_col = cols[0].get_text(strip=True)
                        port_col = cols[1].get_text(strip=True)
                        match = re.match(
                            r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", ip_col
                        )
                        if match and port_col.isdigit():
                            port = int(port_col)
                            if 1 <= port <= 65535:
                                results.append((match.group(1), port, "http", source))
                if results:
                    break
        else:
            tbody = table.find("tbody")
            if tbody is None:
                tbody = table
            rows = tbody.find_all("tr")
            for row in rows:
                cols = row.find_all("td")
                if len(cols) >= 2:
                    ip = cols[0].get_text(strip=True)
                    port_str = cols[1].get_text(strip=True)
                    # Some sites use obfuscated ports — skip non-numeric
                    if not port_str.isdigit():
                        continue
                    port = int(port_str)
                    # Try to detect protocol from columns
                    protocol = "http"
                    if len(cols) >= 7:
                        # Typical column: ip, port, code, country, anonymity, google, https
                        https_col = cols[6].get_text(strip=True).lower()
                        if https_col == "yes":
                            protocol = "https"
                    if 1 <= port <= 65535:
                        match = re.match(
                            r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", ip
                        )
                        if match:
                            results.append((match.group(1), port, protocol, source))
    except Exception as exc:
        logger.debug("HTML parse error for %s: %s", source, exc)
    return results


# ---------------------------------------------------------------------------
# Dispatcher: run all fetchers
# ---------------------------------------------------------------------------

# All fetcher functions — each takes an aiohttp.ClientSession and returns a list
ALL_FETCHERS: list[Any] = [
    fetch_proxyscrape_api_http,
    fetch_proxyscrape_api_socks5,
    fetch_proxyscrape_api_socks4,
    fetch_speedx_http,
    fetch_speedx_socks5,
    fetch_speedx_socks4,
    fetch_clarketm,
    fetch_monosans_http,
    fetch_monosans_socks5,
    fetch_hookzof_http,
    fetch_free_proxy_list_net,
    fetch_sslproxies,
    fetch_socks_proxy_net,
    fetch_proxyscrape_website,
    fetch_proxy_list_download,
]


async def fetch_all_proxies(
    proxy_type: str = "all",
) -> list[tuple[str, int, str, str]]:
    """Run all fetchers concurrently and aggregate results.

    Args:
        proxy_type: Filter by protocol — "http", "socks5", or "all".

    Returns:
        Deduplicated list of (ip, port, protocol, source) tuples.
    """
    async with aiohttp.ClientSession() as session:
        tasks = [fetcher(session) for fetcher in ALL_FETCHERS]
        results_per_fetcher = await asyncio.gather(*tasks, return_exceptions=True)

    all_proxies: list[tuple[str, int, str, str]] = []
    fetcher_stats: dict[str, int] = {}

    for fetcher_func, result in zip(ALL_FETCHERS, results_per_fetcher):
        name = fetcher_func.__name__
        if isinstance(result, Exception):
            logger.warning("Fetcher %s failed: %s", name, result)
            fetcher_stats[name] = 0
            continue
        proxies: list[tuple[str, int, str, str]] = result
        fetcher_stats[name] = len(proxies)
        all_proxies.extend(proxies)

    # Filter by proxy type
    if proxy_type != "all":
        all_proxies = [p for p in all_proxies if p[2] == proxy_type]

    # Deduplicate by (ip, port) — keep first occurrence
    seen: set[tuple[str, int]] = set()
    unique: list[tuple[str, int, str, str]] = []
    for ip, port, protocol, source in all_proxies:
        key = (ip, port)
        if key not in seen:
            seen.add(key)
            unique.append((ip, port, protocol, source))

    logger.info(
        "Fetched %d total proxies (%d unique) from %d sources",
        len(all_proxies),
        len(unique),
        len(ALL_FETCHERS),
    )
    return unique
