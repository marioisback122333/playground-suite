import os
import sys
from pathlib import Path

# Ensure project root is in sys.path regardless of execution directory
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from bypass_link_bot.models import BypassRequest, BypassResult, ShortenRequest, ShortenResult
from bypass_link_bot.core import default_engine
from bypass_link_bot.shorteners import shorten_url

app = FastAPI(
    title="Bypass Link Bot API",
    description="Universal ad-link bypasser and clean link shortener engine",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bypass Link Bot - Ad Bypasser & Link Shortener</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #0a0e17;
            --bg-surface: #111827;
            --bg-elevated: #1e293b;
            --border: #334155;
            --accent-cyan: #06b6d4;
            --accent-purple: #8b5cf6;
            --accent-green: #10b981;
            --accent-red: #ef4444;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            background-color: var(--bg-base);
            color: var(--text-primary);
            font-family: 'Plus Jakarta Sans', sans-serif;
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 2.5rem 1rem;
        }

        .container {
            width: 100%;
            max-width: 840px;
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
        }

        header {
            text-align: center;
            margin-bottom: 0.5rem;
        }

        .logo-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            background: linear-gradient(135deg, rgba(6, 182, 212, 0.15), rgba(139, 92, 246, 0.15));
            border: 1px solid rgba(6, 182, 212, 0.3);
            border-radius: 9999px;
            padding: 0.35rem 1rem;
            font-size: 0.85rem;
            font-family: 'JetBrains Mono', monospace;
            color: var(--accent-cyan);
            margin-bottom: 1rem;
        }

        h1 {
            font-size: 2.5rem;
            font-weight: 700;
            background: linear-gradient(to right, #38bdf8, #818cf8, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -0.025em;
            margin-bottom: 0.5rem;
        }

        p.subtitle {
            color: var(--text-secondary);
            font-size: 1.05rem;
        }

        .card {
            background: var(--bg-surface);
            border: 1px solid var(--border);
            border-radius: 1rem;
            padding: 1.75rem;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4);
        }

        .tabs {
            display: flex;
            gap: 0.5rem;
            background: var(--bg-base);
            padding: 0.35rem;
            border-radius: 0.75rem;
            margin-bottom: 1.25rem;
            border: 1px solid var(--border);
        }

        .tab-btn {
            flex: 1;
            padding: 0.65rem 1rem;
            border-radius: 0.5rem;
            border: none;
            background: transparent;
            color: var(--text-secondary);
            font-weight: 600;
            font-size: 0.95rem;
            cursor: pointer;
            transition: all 0.2s ease;
        }

        .tab-btn.active {
            background: var(--bg-elevated);
            color: var(--text-primary);
            box-shadow: 0 2px 8px rgba(0,0,0,0.25);
        }

        .input-group {
            display: flex;
            flex-direction: column;
            gap: 0.75rem;
        }

        .input-row {
            display: flex;
            gap: 0.75rem;
        }

        input[type="text"] {
            flex: 1;
            background: var(--bg-base);
            border: 1px solid var(--border);
            border-radius: 0.75rem;
            padding: 0.9rem 1.25rem;
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.95rem;
            outline: none;
            transition: border-color 0.2s;
        }

        input[type="text"]:focus {
            border-color: var(--accent-cyan);
            box-shadow: 0 0 0 2px rgba(6, 182, 212, 0.2);
        }

        .btn-primary {
            background: linear-gradient(135deg, #06b6d4, #3b82f6);
            color: #fff;
            border: none;
            border-radius: 0.75rem;
            padding: 0.9rem 1.75rem;
            font-weight: 600;
            font-size: 0.95rem;
            cursor: pointer;
            transition: opacity 0.2s, transform 0.1s;
            white-space: nowrap;
        }

        .btn-primary:hover {
            opacity: 0.9;
            transform: translateY(-1px);
        }

        .btn-primary:active {
            transform: translateY(0);
        }

        .result-box {
            display: none;
            margin-top: 1.5rem;
            background: var(--bg-base);
            border: 1px solid var(--border);
            border-radius: 0.75rem;
            padding: 1.25rem;
        }

        .result-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.75rem;
        }

        .result-badge {
            font-size: 0.75rem;
            font-family: 'JetBrains Mono', monospace;
            padding: 0.25rem 0.6rem;
            border-radius: 9999px;
            background: rgba(16, 185, 129, 0.15);
            color: var(--accent-green);
            border: 1px solid rgba(16, 185, 129, 0.3);
        }

        .dest-link-wrapper {
            display: flex;
            align-items: center;
            gap: 0.5rem;
            background: var(--bg-elevated);
            padding: 0.75rem 1rem;
            border-radius: 0.5rem;
            border: 1px solid var(--border);
        }

        .dest-link {
            flex: 1;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.9rem;
            color: var(--accent-cyan);
            word-break: break-all;
            text-decoration: none;
        }

        .btn-action {
            background: var(--bg-surface);
            border: 1px solid var(--border);
            color: var(--text-primary);
            padding: 0.5rem 0.85rem;
            border-radius: 0.4rem;
            cursor: pointer;
            font-size: 0.8rem;
            font-weight: 500;
        }

        .btn-action:hover {
            background: var(--border);
        }

        .hops-container {
            margin-top: 1rem;
            border-top: 1px solid var(--border);
            padding-top: 1rem;
        }

        .hops-title {
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-muted);
            margin-bottom: 0.5rem;
            font-weight: 600;
        }

        .hop-item {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            color: var(--text-secondary);
            padding: 0.4rem 0;
            display: flex;
            gap: 0.5rem;
            align-items: center;
            border-bottom: 1px dashed rgba(255, 255, 255, 0.05);
        }

        .hop-handler {
            color: var(--accent-purple);
            font-weight: 600;
            background: rgba(139, 92, 246, 0.1);
            padding: 0.1rem 0.4rem;
            border-radius: 4px;
        }

        .supported-tags {
            display: flex;
            flex-wrap: wrap;
            gap: 0.4rem;
            margin-top: 1rem;
        }

        .tag {
            background: var(--bg-base);
            border: 1px solid var(--border);
            color: var(--text-secondary);
            font-size: 0.75rem;
            padding: 0.25rem 0.6rem;
            border-radius: 9999px;
            font-family: 'JetBrains Mono', monospace;
        }

        .spinner {
            display: none;
            width: 20px;
            height: 20px;
            border: 2px solid rgba(255,255,255,0.3);
            border-radius: 50%;
            border-top-color: #fff;
            animation: spin 0.8s ease-in-out infinite;
        }

        @keyframes spin {
            to { transform: rotate(360deg); }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="logo-badge">⚡ UNRESTRICTED BYPASS ENGINE</div>
            <h1>Bypass Link Bot</h1>
            <p class="subtitle">Bypass annoying ads, timers, and multi-step redirects to get the real clean link instantly.</p>
        </header>

        <div class="card">
            <div class="tabs">
                <button class="tab-btn active" id="tabBypass" onclick="switchTab('bypass')">🔓 Bypass Shortlink</button>
                <button class="tab-btn" id="tabShorten" onclick="switchTab('shorten')">🔗 Clean Shorten</button>
            </div>

            <div class="input-group">
                <div class="input-row">
                    <input type="text" id="targetInput" placeholder="Paste shortened or ad link (e.g. adf.ly, ouo.io, bit.ly, linkvertise...)" />
                    <button class="btn-primary" id="submitBtn" onclick="processAction()">
                        <span id="btnText">Bypass Link</span>
                        <div class="spinner" id="btnSpinner"></div>
                    </button>
                </div>
            </div>

            <div class="result-box" id="resultBox">
                <div class="result-header">
                    <span id="resultStatusText" style="font-weight: 600;">Destination Resolved</span>
                    <span class="result-badge" id="resultBadge">0 hops • 0 ms</span>
                </div>
                <div class="dest-link-wrapper">
                    <a href="#" target="_blank" class="dest-link" id="destLink"></a>
                    <button class="btn-action" onclick="copyLink()">Copy</button>
                    <a href="#" target="_blank" id="openLinkBtn" class="btn-action" style="text-decoration:none; display:inline-flex; align-items:center;">Open ↗</a>
                </div>
                <div class="hops-container" id="hopsContainer">
                    <div class="hops-title">Resolution Path:</div>
                    <div id="hopsList"></div>
                </div>
            </div>
        </div>

        <div class="card">
            <h3 style="font-size: 1rem; margin-bottom: 0.5rem; color: var(--text-secondary);">Major Supported Sites & Engines</h3>
            <div class="supported-tags">
                <span class="tag">Linkvertise</span>
                <span class="tag">Adf.ly & Mirrors</span>
                <span class="tag">Ouo.io / Ouo.press</span>
                <span class="tag">Droplink</span>
                <span class="tag">GPLinks</span>
                <span class="tag">Sub2Unlock</span>
                <span class="tag">Boost.ink</span>
                <span class="tag">Sub4Unlock</span>
                <span class="tag">Mediafire Direct</span>
                <span class="tag">Pixeldrain Direct</span>
                <span class="tag">Bit.ly</span>
                <span class="tag">TinyURL</span>
                <span class="tag">is.gd</span>
                <span class="tag">t.co</span>
                <span class="tag">Cutt.ly</span>
                <span class="tag">Base64 / Parameter Wrappers</span>
            </div>
        </div>
    </div>

    <script>
        let currentMode = 'bypass';

        function switchTab(mode) {
            currentMode = mode;
            document.getElementById('tabBypass').classList.toggle('active', mode === 'bypass');
            document.getElementById('tabShorten').classList.toggle('active', mode === 'shorten');
            const input = document.getElementById('targetInput');
            const btnText = document.getElementById('btnText');
            if (mode === 'bypass') {
                input.placeholder = 'Paste shortened or ad link (e.g. adf.ly, ouo.io, bit.ly, linkvertise...)';
                btnText.textContent = 'Bypass Link';
            } else {
                input.placeholder = 'Paste long URL to shorten cleanly without ads...';
                btnText.textContent = 'Shorten Link';
            }
            document.getElementById('resultBox').style.display = 'none';
        }

        async function processAction() {
            const input = document.getElementById('targetInput').value.trim();
            if (!input) return;

            const btnText = document.getElementById('btnText');
            const btnSpinner = document.getElementById('btnSpinner');
            btnText.style.display = 'none';
            btnSpinner.style.display = 'inline-block';

            try {
                if (currentMode === 'bypass') {
                    const res = await fetch('/api/bypass', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ url: input })
                    });
                    const data = await res.json();
                    renderBypassResult(data);
                } else {
                    const res = await fetch('/api/shorten', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ url: input })
                    });
                    const data = await res.json();
                    renderShortenResult(data);
                }
            } catch (err) {
                alert('Request failed: ' + err.message);
            } finally {
                btnText.style.display = 'inline';
                btnSpinner.style.display = 'none';
            }
        }

        function renderBypassResult(data) {
            const box = document.getElementById('resultBox');
            const destLink = document.getElementById('destLink');
            const openLink = document.getElementById('openLinkBtn');
            const badge = document.getElementById('resultBadge');
            const hopsContainer = document.getElementById('hopsContainer');
            const hopsList = document.getElementById('hopsList');

            box.style.display = 'block';
            destLink.textContent = data.destination_url;
            destLink.href = data.destination_url;
            openLink.href = data.destination_url;

            badge.textContent = `${data.total_hops} hop${data.total_hops === 1 ? '' : 's'} • ${data.total_duration_ms} ms`;

            hopsList.innerHTML = '';
            if (data.hops && data.hops.length > 0) {
                hopsContainer.style.display = 'block';
                data.hops.forEach(hop => {
                    const item = document.createElement('div');
                    item.className = 'hop-item';
                    item.innerHTML = `<span>#${hop.step}</span> <span class="hop-handler">${hop.handler}</span> <span>→</span> <span style="word-break:break-all;">${hop.target_url}</span> <span style="margin-left:auto; color:var(--text-muted);">${hop.duration_ms}ms</span>`;
                    hopsList.appendChild(item);
                });
            } else {
                hopsContainer.style.display = 'none';
            }
        }

        function renderShortenResult(data) {
            const box = document.getElementById('resultBox');
            const destLink = document.getElementById('destLink');
            const openLink = document.getElementById('openLinkBtn');
            const badge = document.getElementById('resultBadge');
            const hopsContainer = document.getElementById('hopsContainer');

            box.style.display = 'block';
            destLink.textContent = data.short_url;
            destLink.href = data.short_url;
            openLink.href = data.short_url;
            badge.textContent = `Provider: ${data.service}`;
            hopsContainer.style.display = 'none';
        }

        function copyLink() {
            const link = document.getElementById('destLink').textContent;
            navigator.clipboard.writeText(link);
            alert('Copied to clipboard!');
        }

        // Allow pressing Enter in input
        document.getElementById('targetInput').addEventListener('keydown', (e) => {
            if (e.key === 'Enter') processAction();
        });
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the Web UI dashboard."""
    return HTMLResponse(content=HTML_CONTENT)


@app.post("/api/bypass", response_model=BypassResult)
async def api_bypass(req: BypassRequest):
    """Bypass an ad-protected link or shortened link."""
    result = await default_engine.bypass(
        url=req.url,
        max_hops=req.max_hops,
        timeout=req.timeout
    )
    return result


@app.post("/api/shorten", response_model=ShortenResult)
async def api_shorten(req: ShortenRequest):
    """Cleanly shorten a long URL without ads."""
    result = await shorten_url(url=req.url, service=req.service)
    if not result.success:
        raise HTTPException(status_code=400, detail=result.error or "Shortening failed")
    return result


@app.get("/api/supported")
async def api_supported():
    """List all supported bypass handlers and domains."""
    return {
        "status": "online",
        "handlers": default_engine.get_supported_info()
    }


@app.get("/api/health")
async def api_health():
    """Health check endpoint."""
    return {"status": "ok", "service": "bypass-link-bot"}
