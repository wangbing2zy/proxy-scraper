# Proxy Scraper 🔍

A Python tool for scraping free SOCKS5 and HTTP proxies from the internet and automatically validating their availability.

## Features

- **Multi-source scraping** — 15 proxy sources including ProxyScrape API, TheSpeedX, monosans, clarketm, and HTML-table sites
- **Smart parsing** — Handles plain text (`ip:port`), HTML tables, and JSON API responses
- **Async validation** — Concurrent proxy verification via `aiohttp` with configurable parallelism
- **Rich output** — Colored console output, JSON and CSV export
- **Protocol detection** — Automatic identification of HTTP, HTTPS, SOCKS4, and SOCKS5

## Quick Start

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run with defaults (all proxy types, both JSON + CSV output)
python proxy_scraper.py

# Fetch only SOCKS5 proxies
python proxy_scraper.py --type socks5

# Only show source statistics without validation
python proxy_scraper.py --sources

# Custom timeout and concurrency
python proxy_scraper.py --timeout 8 --concurrent 50

# Filter for fast proxies only (≤ 2000ms response time)
python proxy_scraper.py --min-speed 0  # note: min-speed is a minimum ms threshold
```

## Command-Line Options

| Option | Default | Description |
|---|---|---|
| `--type` | `all` | Proxy type: `http`, `socks5`, or `all` |
| `--timeout` | `10` | Validation timeout in seconds |
| `--concurrent` | `100` | Max concurrent validation requests |
| `--output` | `both` | Export format: `json`, `csv`, or `both` |
| `--min-speed` | `0` | Minimum response time filter (ms); 0 = no filter |
| `--sources` | off | Only show source statistics, skip validation |
| `-v` / `--verbose` | off | Enable debug logging |

## Proxy Sources

The tool scrapes from these sources:

1. **ProxyScrape API** — HTTP, SOCKS5, SOCKS4
2. **TheSpeedX GitHub** — HTTP, SOCKS5, SOCKS4
3. **clarketm GitHub** — HTTP
4. **monosans GitHub** — HTTP, SOCKS5
5. **hookzof GitHub** — SOCKS5
6. **free-proxy-list.net** — HTTP/HTTPS (HTML table)
7. **sslproxies.org** — HTTPS (HTML table)
8. **socks-proxy.net** — SOCKS5 (HTML table)
9. **proxyscrape.com** — Mixed (HTML table)
10. **proxy-list.download** — HTTP, SOCKS5 (JSON API)

## Output Format

### JSON Example
```json
[
  {
    "ip": "1.2.3.4",
    "port": 8080,
    "address": "1.2.3.4:8080",
    "protocol": "http",
    "response_ms": 523.4,
    "source": "speedx-http",
    "verified_at": "2026-05-26T07:30:00+00:00"
  }
]
```

### CSV Columns
`ip, port, address, protocol, response_ms, source, verified_at`

## File Structure

```
proxy-scraper/
├── proxy_scraper.py    # Main entry (CLI + orchestration)
├── fetchers.py         # Proxy source fetchers
├── validator.py        # Async proxy validation
├── utils.py            # Output formatting & file export
├── requirements.txt    # Dependencies
└── README.md           # This file
```

## Requirements

- Python 3.11+
- aiohttp >= 3.9
- beautifulsoup4 >= 4.12

## License

MIT
