#!/usr/bin/env python3
"""Web server for Proxy Scraper — REST API + Web UI.

Provides a FastAPI-based web interface to browse, filter, and download proxies.
Also exposes an API to trigger scraping/validation jobs.

Usage:
    python web_server.py [--port PORT] [--host HOST]
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fetchers import fetch_all_proxies  # noqa: E402
from utils import ProxyResult, export_csv, export_json  # noqa: E402
from validator import validate_proxies  # noqa: E402

from fastapi import FastAPI, Query  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse, HTMLResponse, PlainTextResponse  # noqa: E402
import uvicorn  # noqa: E402

# ---------------------------------------------------------------------------
# Global state — cached proxy data
# ---------------------------------------------------------------------------

_proxy_cache: list[ProxyResult] = []
_cache_time: str = ""
_cache_fetched: int = 0
_scraping_in_progress: bool = False

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Proxy Scraper",
    description="Free proxy aggregator and validator with web interface",
    version="1.1.0",
)

# ---------------------------------------------------------------------------
# HTML page
# ---------------------------------------------------------------------------

_HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>代理抓取器 - 免费代理池</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f172a;color:#e2e8f0;min-height:100vh}
.header{background:linear-gradient(135deg,#1e293b 0%,#0f172a 100%);border-bottom:1px solid #334155;padding:20px 24px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}
.header h1{font-size:22px;font-weight:700;color:#38bdf8}
.header h1 span{color:#94a3b8;font-weight:400;font-size:14px;margin-left:8px}
.stats{display:flex;gap:16px;flex-wrap:wrap}
.stat{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:8px 16px;text-align:center;min-width:90px}
.stat .num{font-size:22px;font-weight:700;color:#38bdf8}
.stat .label{font-size:11px;color:#94a3b8;text-transform:uppercase;margin-top:2px}
.toolbar{background:#1e293b;border-bottom:1px solid #334155;padding:12px 24px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.toolbar select,.toolbar input,.toolbar button{height:34px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#e2e8f0;padding:0 12px;font-size:13px;outline:none;transition:border-color .2s}
.toolbar select:focus,.toolbar input:focus{border-color:#38bdf8}
.toolbar button{cursor:pointer;font-weight:600;transition:all .2s}
.btn-primary{background:#0284c7 !important;border-color:#0284c7 !important;color:#fff !important}
.btn-primary:hover{background:#0369a1 !important}
.btn-primary:disabled{opacity:.5;cursor:not-allowed}
.btn-secondary{background:#334155 !important;border-color:#475569 !important;color:#e2e8f0 !important}
.btn-secondary:hover{background:#475569 !important}
.btn-scrape{background:#059669 !important;border-color:#059669 !important;color:#fff !important}
.btn-scrape:hover{background:#047857 !important}
.btn-scrape:disabled{opacity:.5;cursor:not-allowed}
.table-wrap{padding:16px 24px;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px}
thead{position:sticky;top:0;z-index:1}
th{background:#1e293b;color:#94a3b8;text-transform:uppercase;font-size:11px;font-weight:600;padding:10px 12px;text-align:left;border-bottom:2px solid #334155;cursor:pointer;user-select:none;white-space:nowrap}
th:hover{color:#e2e8f0}
th .arrow{margin-left:4px;font-size:10px;opacity:.5}
th.sorted .arrow{opacity:1;color:#38bdf8}
td{padding:8px 12px;border-bottom:1px solid #1e293b;white-space:nowrap}
tr:hover td{background:#1e293b}
.tag{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600}
.tag-http{background:#064e3b;color:#6ee7b7}
.tag-https{background:#1e3a5f;color:#7dd3fc}
.tag-socks4{background:#422006;color:#fbbf24}
.tag-socks5{background:#3b0764;color:#c084fc}
.speed-fast{color:#4ade80;font-weight:600}
.speed-mid{color:#facc15;font-weight:600}
.speed-slow{color:#f87171;font-weight:600}
.copy-btn{background:none;border:1px solid #475569;color:#94a3b8;border-radius:4px;padding:2px 8px;font-size:11px;cursor:pointer;transition:all .2s}
.copy-btn:hover{border-color:#38bdf8;color:#38bdf8}
.copy-btn.copied{border-color:#4ade80;color:#4ade80}
.empty-state{text-align:center;padding:60px 20px;color:#64748b}
.empty-state .icon{font-size:48px;margin-bottom:12px}
.empty-state p{font-size:15px;margin-top:8px}
.loading{text-align:center;padding:40px;color:#38bdf8}
.loading .spinner{display:inline-block;width:24px;height:24px;border:3px solid #334155;border-top-color:#38bdf8;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.footer{padding:16px 24px;text-align:center;color:#475569;font-size:12px;border-top:1px solid #1e293b}
.pagination{display:flex;justify-content:center;align-items:center;gap:8px;padding:12px 24px}
.pagination button{height:32px;min-width:32px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#e2e8f0;cursor:pointer;font-size:13px;transition:all .2s}
.pagination button:hover:not(:disabled){background:#334155}
.pagination button:disabled{opacity:.3;cursor:not-allowed}
.pagination button.active{background:#0284c7;border-color:#0284c7}
.pagination .page-info{color:#94a3b8;font-size:13px}
</style>
</head>
<body>

<div class="header">
  <h1>代理抓取器 <span>免费代理池</span></h1>
  <div class="stats">
    <div class="stat"><div class="num" id="stat-total">0</div><div class="label">总计</div></div>
    <div class="stat"><div class="num" id="stat-http">0</div><div class="label">HTTP</div></div>
    <div class="stat"><div class="num" id="stat-socks5">0</div><div class="label">SOCKS5</div></div>
    <div class="stat"><div class="num" id="stat-fast">0</div><div class="label">&lt;1秒</div></div>
    <div class="stat"><div class="num" id="stat-time">--</div><div class="label">更新时间</div></div>
  </div>
</div>

<div class="toolbar">
  <select id="filter-type">
    <option value="all">全部类型</option>
    <option value="http">HTTP</option>
    <option value="https">HTTPS</option>
    <option value="socks4">SOCKS4</option>
    <option value="socks5">SOCKS5</option>
  </select>
  <select id="filter-speed">
    <option value="0">不限速度</option>
    <option value="1000">&lt; 1秒</option>
    <option value="2000">&lt; 2秒</option>
    <option value="3000">&lt; 3秒</option>
    <option value="5000">&lt; 5秒</option>
  </select>
  <input type="text" id="search" placeholder="搜索IP或来源..." style="width:200px">
  <button class="btn-primary" onclick="loadProxies()">刷新</button>
  <button class="btn-scrape" id="scrape-btn" onclick="startScrape()">开始抓取</button>
  <div style="flex:1"></div>
  <button class="btn-secondary" onclick="downloadJSON()">下载JSON</button>
  <button class="btn-secondary" onclick="downloadCSV()">下载CSV</button>
  <button class="btn-secondary" onclick="copyAll()">全部复制</button>
</div>

<div class="table-wrap">
  <table>
    <thead>
      <tr>
        <th onclick="sortBy('index')"># <span class="arrow">&#9650;</span></th>
        <th onclick="sortBy('address')">地址 <span class="arrow">&#9650;</span></th>
        <th onclick="sortBy('protocol')">协议 <span class="arrow">&#9650;</span></th>
        <th onclick="sortBy('response_ms')">响应时间 <span class="arrow">&#9650;</span></th>
        <th onclick="sortBy('source')">来源 <span class="arrow">&#9650;</span></th>
        <th>验证时间</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody id="proxy-tbody"></tbody>
  </table>
</div>

<div class="pagination" id="pagination"></div>

<div class="footer">
  代理抓取器 v1.1.0 &mdash; 数据来自公共免费代理源，代理自动验证可用性。
</div>

<script>
let allProxies = [];
let sortField = 'response_ms';
let sortAsc = true;
let currentPage = 1;
const PAGE_SIZE = 50;

function speedClass(ms) {
  if (ms < 1000) return 'speed-fast';
  if (ms < 3000) return 'speed-mid';
  return 'speed-slow';
}

function protoClass(p) {
  return 'tag tag-' + p;
}

function fmtTime(iso) {
  if (!iso) return '--';
  const d = new Date(iso);
  return d.toLocaleString('zh-CN', {month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
}

function getFiltered() {
  const type = document.getElementById('filter-type').value;
  const speed = parseInt(document.getElementById('filter-speed').value);
  const search = document.getElementById('search').value.toLowerCase();
  return allProxies.filter(p => {
    if (type !== 'all' && p.protocol !== type) return false;
    if (speed > 0 && p.response_ms >= speed) return false;
    if (search && !p.address.includes(search) && !p.source.toLowerCase().includes(search)) return false;
    return true;
  });
}

function renderTable() {
  const filtered = getFiltered();
  // Sort
  filtered.sort((a, b) => {
    let va = a[sortField], vb = b[sortField];
    if (sortField === 'index') { va = a._idx; vb = b._idx; }
    if (typeof va === 'string') va = va.toLowerCase();
    if (typeof vb === 'string') vb = vb.toLowerCase();
    if (va < vb) return sortAsc ? -1 : 1;
    if (va > vb) return sortAsc ? 1 : -1;
    return 0;
  });

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (currentPage > totalPages) currentPage = totalPages;
  const start = (currentPage - 1) * PAGE_SIZE;
  const page = filtered.slice(start, start + PAGE_SIZE);

  const tbody = document.getElementById('proxy-tbody');
  if (page.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7"><div class="empty-state"><div class="icon">&#128269;</div><p>暂无代理数据，点击「开始抓取」获取并验证代理。</p></div></td></tr>';
  } else {
    tbody.innerHTML = page.map((p, i) => `<tr>
      <td style="color:#64748b">${start + i + 1}</td>
      <td style="font-family:monospace;font-weight:500">${p.address}</td>
      <td><span class="${protoClass(p.protocol)}">${p.protocol.toUpperCase()}</span></td>
      <td class="${speedClass(p.response_ms)}">${p.response_ms.toFixed(0)}ms</td>
      <td style="color:#94a3b8;font-size:12px">${p.source}</td>
      <td style="color:#64748b;font-size:12px">${fmtTime(p.verified_at)}</td>
      <td><button class="copy-btn" onclick="copyProxy('${p.address}',this)">复制</button></td>
    </tr>`).join('');
  }

  // Pagination
  const pagDiv = document.getElementById('pagination');
  if (totalPages <= 1) { pagDiv.innerHTML = ''; return; }
  let html = `<button ${currentPage===1?'disabled':''} onclick="goPage(1)">&laquo;</button>`;
  html += `<button ${currentPage===1?'disabled':''} onclick="goPage(${currentPage-1})">&lsaquo;</button>`;
  const startP = Math.max(1, currentPage - 2), endP = Math.min(totalPages, currentPage + 2);
  for (let i = startP; i <= endP; i++) {
    html += `<button class="${i===currentPage?'active':''}" onclick="goPage(${i})">${i}</button>`;
  }
  html += `<button ${currentPage===totalPages?'disabled':''} onclick="goPage(${currentPage+1})">&rsaquo;</button>`;
  html += `<button ${currentPage===totalPages?'disabled':''} onclick="goPage(${totalPages})">&raquo;</button>`;
  html += `<span class="page-info">共 ${filtered.length} 条</span>`;
  pagDiv.innerHTML = html;
}

function goPage(n) { currentPage = n; renderTable(); }

function sortBy(field) {
  if (sortField === field) { sortAsc = !sortAsc; } else { sortField = field; sortAsc = true; }
  renderTable();
}

function updateStats() {
  document.getElementById('stat-total').textContent = allProxies.length;
  document.getElementById('stat-http').textContent = allProxies.filter(p=>p.protocol==='http'||p.protocol==='https').length;
  document.getElementById('stat-socks5').textContent = allProxies.filter(p=>p.protocol==='socks5').length;
  document.getElementById('stat-fast').textContent = allProxies.filter(p=>p.response_ms<1000).length;
  document.getElementById('stat-time').textContent = _cacheTime || '--';
}

let _cacheTime = '';

async function loadProxies() {
  try {
    const resp = await fetch('/api/proxies');
    const data = await resp.json();
    allProxies = (data.proxies || []).map((p, i) => ({...p, _idx: i+1}));
    _cacheTime = data.updated_at ? new Date(data.updated_at).toLocaleTimeString('zh-CN') : '--';
    currentPage = 1;
    updateStats();
    renderTable();
  } catch(e) {
    console.error('加载代理失败:', e);
  }
}

async function startScrape() {
  const btn = document.getElementById('scrape-btn');
  btn.disabled = true;
  btn.textContent = '抓取中...';
  try {
    const resp = await fetch('/api/scrape', {method:'POST'});
    const data = await resp.json();
    if (data.status === 'ok') {
      allProxies = (data.proxies || []).map((p, i) => ({...p, _idx: i+1}));
      _cacheTime = new Date().toLocaleTimeString('zh-CN');
      currentPage = 1;
      updateStats();
      renderTable();
    } else if (data.status === 'already_running') {
      alert('正在抓取中，请稍候...');
    }
  } catch(e) {
    console.error('抓取失败:', e);
    alert('抓取失败: ' + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = '开始抓取';
  }
}

function downloadJSON() {
  const filtered = getFiltered();
  const blob = new Blob([JSON.stringify(filtered, null, 2)], {type:'application/json'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = 'proxies.json'; a.click();
  URL.revokeObjectURL(url);
}

function downloadCSV() {
  const filtered = getFiltered();
  if (!filtered.length) return;
  const keys = Object.keys(filtered[0]).filter(k=>k!=='_idx');
  let csv = keys.join(',') + '\\n';
  filtered.forEach(r => { csv += keys.map(k => JSON.stringify(r[k]??'')).join(',') + '\\n'; });
  const blob = new Blob([csv], {type:'text/csv'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = 'proxies.csv'; a.click();
  URL.revokeObjectURL(url);
}

function copyAll() {
  const filtered = getFiltered();
  const text = filtered.map(p => p.address).join('\\n');
  navigator.clipboard.writeText(text).then(() => {
    alert('已复制 ' + filtered.length + ' 个代理地址到剪贴板！');
  });
}

function copyProxy(addr, btn) {
  navigator.clipboard.writeText(addr).then(() => {
    btn.textContent = '已复制!';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = '复制'; btn.classList.remove('copied'); }, 1500);
  });
}

document.getElementById('filter-type').addEventListener('change', () => { currentPage = 1; renderTable(); });
document.getElementById('filter-speed').addEventListener('change', () => { currentPage = 1; renderTable(); });
document.getElementById('search').addEventListener('input', () => { currentPage = 1; renderTable(); });

// Load on page open
loadProxies();
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the web UI."""
    return _HTML_PAGE


@app.get("/api/proxies")
async def get_proxies(
    type: Optional[str] = Query("all", description="Filter by protocol: http, https, socks4, socks5, all"),
    min_speed: Optional[float] = Query(0, description="Minimum response time in ms (0 = no filter)"),
    max_speed: Optional[float] = Query(0, description="Maximum response time in ms (0 = no filter)"),
    limit: Optional[int] = Query(0, description="Max results (0 = all)"),
    format: Optional[str] = Query("json", description="Output format: json or txt"),
):
    """Get the cached proxy list with optional filters."""
    proxies = _proxy_cache[:]

    # Filter by type
    if type and type != "all":
        proxies = [p for p in proxies if p.protocol == type]

    # Filter by speed
    if min_speed > 0:
        proxies = [p for p in proxies if p.response_ms >= min_speed]
    if max_speed > 0:
        proxies = [p for p in proxies if p.response_ms <= max_speed]

    # Limit
    if limit > 0:
        proxies = proxies[:limit]

    if format == "txt":
        text = "\n".join(p.address for p in proxies)
        return PlainTextResponse(text)

    return {
        "total": len(proxies),
        "updated_at": _cache_time,
        "fetched_count": _cache_fetched,
        "proxies": [p.to_dict() for p in proxies],
    }


@app.post("/api/scrape")
async def trigger_scrape(
    type: str = Query("all", description="Proxy type: http, socks5, all"),
    timeout: float = Query(10, description="Validation timeout in seconds"),
    concurrent: int = Query(100, description="Max concurrent validations"),
):
    """Trigger a scrape + validate job. Returns results when done."""
    global _proxy_cache, _cache_time, _cache_fetched, _scraping_in_progress

    if _scraping_in_progress:
        return {"status": "already_running", "message": "A scraping job is already in progress"}

    _scraping_in_progress = True
    try:
        # Fetch
        raw_proxies = await fetch_all_proxies(proxy_type=type)
        _cache_fetched = len(raw_proxies)

        if not raw_proxies:
            return {"status": "ok", "message": "No proxies found", "count": 0, "proxies": []}

        # Validate
        valid = await validate_proxies(raw_proxies, timeout=timeout, concurrent=concurrent)

        # Update cache
        _proxy_cache = valid
        _cache_time = datetime.now(timezone.utc).isoformat()

        return {
            "status": "ok",
            "message": f"Found {len(valid)} valid proxies from {len(raw_proxies)} fetched",
            "fetched": len(raw_proxies),
            "count": len(valid),
            "proxies": [p.to_dict() for p in valid],
        }
    finally:
        _scraping_in_progress = False


@app.get("/api/status")
async def get_status():
    """Get current scraper status."""
    return {
        "cached_proxies": len(_proxy_cache),
        "updated_at": _cache_time,
        "fetched_count": _cache_fetched,
        "scraping_in_progress": _scraping_in_progress,
    }


@app.get("/api/proxies/txt")
async def get_proxies_txt(
    type: Optional[str] = Query("all"),
    max_speed: Optional[float] = Query(0),
    limit: Optional[int] = Query(0),
):
    """Get proxies as plain text (ip:port per line). Easy for scripts."""
    proxies = _proxy_cache[:]
    if type and type != "all":
        proxies = [p for p in proxies if p.protocol == type]
    if max_speed > 0:
        proxies = [p for p in proxies if p.response_ms <= max_speed]
    if limit > 0:
        proxies = proxies[:limit]

    text = "\n".join(p.address for p in proxies)
    return PlainTextResponse(text)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Proxy Scraper Web Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    parser.add_argument("--preload", action="store_true", help="Scrape proxies on startup")
    args = parser.parse_args()

    if args.preload:
        print("Pre-loading proxies...")
        import asyncio as _aio
        async def _preload():
            global _proxy_cache, _cache_time, _cache_fetched
            raw = await fetch_all_proxies()
            _cache_fetched = len(raw)
            if raw:
                valid = await validate_proxies(raw)
                _proxy_cache = valid
                _cache_time = datetime.now(timezone.utc).isoformat()
                print(f"Loaded {len(valid)} valid proxies")
        _aio.run(_preload())

    print(f"Starting web server on http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
