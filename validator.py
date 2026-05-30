"""Proxy validator: async concurrent proxy verification.

Tests each proxy by making a request through it to a lightweight target URL,
measures response time, and returns ProxyResult objects for working proxies.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Sequence

import aiohttp

from utils import ProxyResult, print_progress

logger = logging.getLogger(__name__)

# Target URLs for validation — lightweight endpoints that return IP info
_VALIDATION_URLS = [
    "http://httpbin.org/ip",
    "http://ip-api.com/json",
]

# Default timeout for each proxy validation attempt (seconds)
_DEFAULT_TIMEOUT = 10

# Default max concurrency
_DEFAULT_CONCURRENT = 100


def _proxy_url(ip: str, port: int, protocol: str) -> str:
    """Build a proxy URL string from components.

    Examples:
        http  -> http://ip:port
        https -> http://ip:port  (proxy URL is always http for CONNECT)
        socks5 -> socks5://ip:port
        socks4 -> socks4://ip:port
    """
    proto = protocol.lower()
    if proto in ("http", "https"):
        # For HTTP/HTTPS proxies, the proxy URL uses http://
        return f"http://{ip}:{port}"
    return f"{proto}://{ip}:{port}"


async def _validate_single(
    session: aiohttp.ClientSession,
    ip: str,
    port: int,
    protocol: str,
    source: str,
    timeout: float,
    semaphore: asyncio.Semaphore,
) -> ProxyResult | None:
    """Validate a single proxy by making a request through it.

    Returns a ProxyResult if the proxy works, or None if it fails.
    """
    proxy_str = _proxy_url(ip, port, protocol)
    async with semaphore:
        try:
            start = time.monotonic()
            async with session.get(
                _VALIDATION_URLS[0],
                proxy=proxy_str,
                timeout=aiohttp.ClientTimeout(total=timeout),
                allow_redirects=True,
            ) as resp:
                if resp.status != 200:
                    return None
                # Read at least part of the body to confirm connectivity
                await resp.read()
            elapsed_ms = (time.monotonic() - start) * 1000
            return ProxyResult(
                ip=ip,
                port=port,
                protocol=protocol,
                response_ms=elapsed_ms,
                source=source,
            )
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            OSError,
            ConnectionError,
        ) as exc:
            logger.debug("Proxy %s:%d (%s) failed: %s", ip, port, protocol, exc)
            return None


async def validate_proxies(
    proxies: Sequence[tuple[str, int, str, str]],
    timeout: float = _DEFAULT_TIMEOUT,
    concurrent: int = _DEFAULT_CONCURRENT,
) -> list[ProxyResult]:
    """Validate a list of proxies concurrently.

    Args:
        proxies: List of (ip, port, protocol, source) tuples.
        timeout: Timeout in seconds for each validation request.
        concurrent: Maximum number of concurrent validations.

    Returns:
        List of ProxyResult for proxies that passed validation,
        sorted by response time (fastest first).
    """
    if not proxies:
        return []

    semaphore = asyncio.Semaphore(concurrent)
    total = len(proxies)
    completed = 0
    valid_count = 0
    lock = asyncio.Lock()

    async def _tracked_validate(
        session: aiohttp.ClientSession,
        ip: str,
        port: int,
        protocol: str,
        source: str,
    ) -> ProxyResult | None:
        nonlocal completed, valid_count
        result = await _validate_single(
            session, ip, port, protocol, source, timeout, semaphore
        )
        async with lock:
            completed += 1
            if result is not None:
                valid_count += 1
            print_progress(completed, total, valid_count)
        return result

    connector = aiohttp.TCPConnector(limit=concurrent, limit_per_host=5)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [
            _tracked_validate(session, ip, port, protocol, source)
            for ip, port, protocol, source in proxies
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    # Collect successful results
    valid: list[ProxyResult] = []
    for result in results:
        if isinstance(result, ProxyResult):
            valid.append(result)

    # Sort by response time (fastest first)
    valid.sort(key=lambda p: p.response_ms)

    logger.info("Validated %d/%d proxies successfully", len(valid), total)
    return valid
