import re
from typing import Optional
from app.cloner.models import SnapshotMetadata


BANNER_CSS = """
<style id="wayback-machine-injected-styles">
#wayback-archive-banner {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 52px;
    background: linear-gradient(180deg, #1f242d 0%, #15181e 100%);
    border-bottom: 2px solid #ffcc00;
    color: #e5e7eb;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
    z-index: 2147483647;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 16px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.4);
    box-sizing: border-box;
    transition: transform 0.3s ease;
}
#wayback-archive-banner.collapsed {
    transform: translateY(-52px);
}
#wayback-banner-restore-btn {
    position: fixed;
    top: 4px;
    right: 16px;
    background: #ffcc00;
    color: #111;
    font-weight: 700;
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 4px;
    cursor: pointer;
    z-index: 2147483646;
    display: none;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
    border: none;
}
.wb-col-left {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
}
.wb-logo {
    display: flex;
    align-items: center;
    gap: 6px;
    font-weight: 800;
    color: #ffcc00;
    letter-spacing: 0.5px;
    white-space: nowrap;
    text-decoration: none;
}
.wb-logo span.icon {
    font-size: 18px;
}
.wb-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.wb-url {
    color: #93c5fd;
    text-decoration: underline;
    max-width: 320px;
    overflow: hidden;
    text-overflow: ellipsis;
    display: inline-block;
    vertical-align: middle;
}
.wb-badge {
    background: #374151;
    color: #f3f4f6;
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 11px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.wb-badge-highlight {
    background: #065f46;
    color: #a7f3d0;
}
.wb-col-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
}
.wb-btn {
    background: #374151;
    color: #f9fafb;
    border: 1px solid #4b5563;
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 12px;
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    transition: background 0.15s ease;
}
.wb-btn:hover {
    background: #4b5563;
    color: #ffffff;
}
.wb-btn-primary {
    background: #2563eb;
    border-color: #1d4ed8;
}
.wb-btn-primary:hover {
    background: #1d4ed8;
}
.wb-close {
    background: transparent;
    border: none;
    color: #9ca3af;
    font-size: 16px;
    cursor: pointer;
    padding: 4px 8px;
    margin-left: 4px;
}
.wb-close:hover {
    color: #ffffff;
}
body.wayback-padded {
    margin-top: 52px !important;
}
</style>
"""

BANNER_JS = """
<script id="wayback-machine-injected-script">
(function() {
    function initWaybackBanner() {
        document.body.classList.add('wayback-padded');
        var banner = document.getElementById('wayback-archive-banner');
        var restoreBtn = document.getElementById('wayback-banner-restore-btn');
        var closeBtn = document.getElementById('wayback-close-btn');

        if (closeBtn && banner && restoreBtn) {
            closeBtn.addEventListener('click', function(e) {
                e.preventDefault();
                banner.classList.add('collapsed');
                document.body.classList.remove('wayback-padded');
                restoreBtn.style.display = 'block';
            });

            restoreBtn.addEventListener('click', function(e) {
                e.preventDefault();
                banner.classList.remove('collapsed');
                document.body.classList.add('wayback-padded');
                restoreBtn.style.display = 'none';
            });
        }
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initWaybackBanner);
    } else {
        initWaybackBanner();
    }
})();
</script>
"""


def generate_wayback_banner(meta: SnapshotMetadata, is_raw_view: bool = False) -> str:
    """Generate HTML string for the Wayback archival banner."""
    date_str = meta.human_date()
    size_str = meta.human_size()
    assets_cnt = meta.total_assets
    raw_toggle_url = f"/archive/{meta.project_id}/raw/{meta.entry_file}"
    archive_url = f"/archive/{meta.project_id}/{meta.entry_file}"
    download_url = f"/api/projects/{meta.project_id}/download"

    toggle_btn = (
        f'<a href="{archive_url}" class="wb-btn">🏛️ Wayback Mode</a>'
        if is_raw_view
        else f'<a href="{raw_toggle_url}" class="wb-btn">✨ Pristine Raw</a>'
    )

    return f"""
{BANNER_CSS}
<div id="wayback-archive-banner">
    <div class="wb-col-left">
        <a href="/" class="wb-logo" title="Wayback Clone Engine Dashboard">
            <span class="icon">🏛️</span>
            <span>WAYBACK SNAPSHOT</span>
        </a>
        <div class="wb-meta">
            <span class="wb-badge wb-badge-highlight">ARCHIVED</span>
            <span class="wb-badge" title="Snapshot timestamp">{date_str}</span>
            <a href="{meta.original_url}" target="_blank" rel="noopener noreferrer" class="wb-url" title="{meta.original_url}">
                🔗 {meta.original_url}
            </a>
            <span class="wb-badge">📦 {assets_cnt} assets</span>
            <span class="wb-badge">💾 {size_str}</span>
        </div>
    </div>
    <div class="wb-col-right">
        {toggle_btn}
        <a href="{download_url}" class="wb-btn wb-btn-primary" title="Download Complete Offline Zip">
            ⬇️ Export ZIP
        </a>
        <button id="wayback-close-btn" class="wb-close" title="Hide Toolbar">✕</button>
    </div>
</div>
<button id="wayback-banner-restore-btn" title="Restore Wayback Banner">🏛️ Show Archive Bar</button>
{BANNER_JS}
"""


def inject_banner_into_html(html: str, meta: SnapshotMetadata, is_raw_view: bool = False) -> str:
    """Inject Wayback Machine banner right after <body> tag or at the top."""
    banner_code = generate_wayback_banner(meta, is_raw_view=is_raw_view)
    body_match = re.search(r"<body[^>]*>", html, re.IGNORECASE)
    if body_match:
        idx = body_match.end()
        return html[:idx] + banner_code + html[idx:]
    return banner_code + html
