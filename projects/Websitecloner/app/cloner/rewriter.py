import os
import re
import posixpath
import hashlib
from urllib.parse import urlparse, urljoin, urldefrag, unquote
from typing import Dict, Set, Tuple, Optional, List
from bs4 import BeautifulSoup
from app.cloner.models import AssetType


CSS_URL_REGEX = re.compile(
    r"""url\(\s*(['"]?)(.*?)\1\s*\)""",
    re.IGNORECASE
)
CSS_IMPORT_REGEX = re.compile(
    r"""@import\s+(?:url\(\s*)?(['"]?)([^'"\)\s]+)\1(?:\s*\))?""",
    re.IGNORECASE
)

# Extension mappings to AssetType
EXT_TO_TYPE = {
    # Styles
    ".css": AssetType.CSS,
    # Scripts
    ".js": AssetType.JS,
    ".mjs": AssetType.JS,
    # Images
    ".png": AssetType.IMAGE,
    ".jpg": AssetType.IMAGE,
    ".jpeg": AssetType.IMAGE,
    ".gif": AssetType.IMAGE,
    ".svg": AssetType.IMAGE,
    ".webp": AssetType.IMAGE,
    ".ico": AssetType.IMAGE,
    ".bmp": AssetType.IMAGE,
    ".avif": AssetType.IMAGE,
    # Fonts
    ".woff": AssetType.FONT,
    ".woff2": AssetType.FONT,
    ".ttf": AssetType.FONT,
    ".eot": AssetType.FONT,
    ".otf": AssetType.FONT,
    # Media
    ".mp4": AssetType.MEDIA,
    ".webm": AssetType.MEDIA,
    ".mp3": AssetType.MEDIA,
    ".ogg": AssetType.MEDIA,
    ".wav": AssetType.MEDIA,
    # Pages
    ".html": AssetType.HTML,
    ".htm": AssetType.HTML,
}


def sanitize_filename(name: str) -> str:
    """Sanitize string to be safe on all filesystems."""
    name = re.sub(r'[\\/*?:"<>|]', "_", name)
    return name[:120]


def guess_asset_type(url: str, content_type: str = "") -> AssetType:
    """Determine asset type from URL and content-type."""
    parsed = urlparse(url)
    ext = posixpath.splitext(parsed.path)[1].lower()
    if ext in EXT_TO_TYPE:
        return EXT_TO_TYPE[ext]
    
    ct = content_type.lower()
    if "text/css" in ct:
        return AssetType.CSS
    if "javascript" in ct:
        return AssetType.JS
    if "image/" in ct:
        return AssetType.IMAGE
    if "font/" in ct or "woff" in ct:
        return AssetType.FONT
    if "audio/" in ct or "video/" in ct:
        return AssetType.MEDIA
    if "text/html" in ct:
        return AssetType.HTML
    return AssetType.OTHER


class URLMapper:
    """
    Maps original URLs (internal and external) to safe, deterministic local paths
    within a snapshot archive.
    """

    def __init__(self, base_url: str):
        parsed = urlparse(base_url)
        self.base_url = base_url
        self.base_domain = parsed.netloc.lower()
        self.base_scheme = parsed.scheme.lower()
        self._url_to_path: Dict[str, str] = {}
        self._used_paths: Set[str] = set()

    def normalize_url(self, raw_url: str, current_page_url: str) -> str:
        """Resolve raw relative/protocol URLs into full absolute URLs without fragments."""
        if not raw_url:
            return ""
        raw_url = raw_url.strip()
        if raw_url.startswith(("javascript:", "mailto:", "tel:", "data:", "#")):
            return ""
        
        # Resolve against current page URL
        full_url = urljoin(current_page_url, raw_url)
        full_url, _ = urldefrag(full_url)
        return full_url

    def is_same_domain(self, url: str) -> bool:
        """Check if URL belongs to the base website domain."""
        parsed = urlparse(url)
        if not parsed.netloc:
            return True
        domain = parsed.netloc.lower()
        return domain == self.base_domain or domain.endswith("." + self.base_domain)

    def url_to_local_path(self, url: str, is_html_page: bool = False) -> str:
        """
        Convert an absolute URL to a deterministic, filesystem-safe relative path.
        """
        if url in self._url_to_path:
            return self._url_to_path[url]

        parsed = urlparse(url)
        path = unquote(parsed.path or "/")
        query = parsed.query

        # Determine target extension
        root, ext = posixpath.splitext(path)
        ext = ext.lower()

        # Handle root or directories
        if is_html_page:
            if not ext or ext not in (".html", ".htm", ".php", ".asp", ".aspx", ".jsp"):
                if path.endswith("/"):
                    clean_path = path.strip("/")
                    rel_path = f"{clean_path}/index.html" if clean_path else "index.html"
                else:
                    clean_path = path.strip("/")
                    rel_path = f"{clean_path}.html" if clean_path else "index.html"
            else:
                clean_path = path.strip("/")
                rel_path = clean_path if clean_path else "index.html"
        else:
            clean_path = path.strip("/")
            if not clean_path:
                clean_path = "asset"
            rel_path = clean_path

        # If asset is from an external domain, namespace it safely under _external/
        netloc = parsed.netloc.lower()
        if netloc and netloc != self.base_domain:
            safe_netloc = sanitize_filename(netloc)
            rel_path = posixpath.join("_external", safe_netloc, rel_path)

        # Append hash if query parameters differentiate assets
        if query:
            q_hash = hashlib.md5(query.encode("utf-8")).hexdigest()[:8]
            p_dir, p_file = posixpath.split(rel_path)
            f_root, f_ext = posixpath.splitext(p_file)
            p_file = f"{f_root}_{q_hash}{f_ext}"
            rel_path = posixpath.join(p_dir, p_file) if p_dir else p_file

        # Sanitize parts
        parts = [sanitize_filename(p) for p in rel_path.split("/") if p and p != ".."]
        final_path = posixpath.join(*parts) if parts else "index.html"

        # Avoid collision
        counter = 1
        candidate = final_path
        while candidate in self._used_paths:
            p_root, p_ext = posixpath.splitext(final_path)
            candidate = f"{p_root}_{counter}{p_ext}"
            counter += 1

        self._used_paths.add(candidate)
        self._url_to_path[url] = candidate
        return candidate


def calculate_relative_link(source_local_path: str, target_local_path: str) -> str:
    """
    Calculate relative posix path from source HTML file directory to target asset/page.
    E.g. source: "pages/about.html" (dir is "pages"), target: "assets/css/style.css"
    result: "../assets/css/style.css"
    """
    source_dir = posixpath.dirname(source_local_path)
    rel = posixpath.relpath(target_local_path, start=source_dir or ".")
    return rel


class LinkRewriter:
    """
    Extracts and rewrites asset and hyperlink references inside HTML and CSS.
    """

    def __init__(self, mapper: URLMapper):
        self.mapper = mapper

    def extract_assets_and_links(
        self, html_content: str, page_url: str
    ) -> Tuple[List[Tuple[str, AssetType]], List[str]]:
        """
        Extract all asset URLs (with types) and all HTML hyperlinks (<a href>)
        from HTML page.
        """
        soup = BeautifulSoup(html_content, "lxml")
        assets: List[Tuple[str, AssetType]] = []
        links: List[str] = []
        seen_assets: Set[str] = set()
        seen_links: Set[str] = set()

        def add_asset(raw: str, default_type: AssetType):
            resolved = self.mapper.normalize_url(raw, page_url)
            if resolved and resolved not in seen_assets:
                seen_assets.add(resolved)
                guessed = guess_asset_type(resolved)
                final_type = guessed if guessed != AssetType.OTHER else default_type
                assets.append((resolved, final_type))

        # 1. Stylesheets & icons in <link>
        for link_tag in soup.find_all("link"):
            rel = link_tag.get("rel", [])
            if isinstance(rel, str):
                rel = [rel]
            rel_str = " ".join(rel).lower()
            href = link_tag.get("href")
            if not href:
                continue
            if "stylesheet" in rel_str:
                add_asset(href, AssetType.CSS)
            elif any(k in rel_str for k in ("icon", "apple-touch-icon", "shortcut")):
                add_asset(href, AssetType.IMAGE)
            elif "preload" in rel_str or "prefetch" in rel_str:
                as_attr = link_tag.get("as", "")
                if as_attr == "style":
                    add_asset(href, AssetType.CSS)
                elif as_attr == "script":
                    add_asset(href, AssetType.JS)
                elif as_attr == "font":
                    add_asset(href, AssetType.FONT)
                elif as_attr == "image":
                    add_asset(href, AssetType.IMAGE)
                else:
                    add_asset(href, AssetType.OTHER)

        # 2. Scripts <script src>
        for script in soup.find_all("script"):
            src = script.get("src")
            if src:
                add_asset(src, AssetType.JS)

        # 3. Images <img>
        for img in soup.find_all("img"):
            for attr in ("src", "data-src", "data-original"):
                src = img.get(attr)
                if src:
                    add_asset(src, AssetType.IMAGE)
            # Handle srcset
            srcset = img.get("srcset")
            if srcset:
                for candidate in self._parse_srcset(srcset):
                    add_asset(candidate, AssetType.IMAGE)

        # 4. <picture> <source srcset>
        for source in soup.find_all("source"):
            src = source.get("src")
            if src:
                add_asset(src, AssetType.MEDIA)
            srcset = source.get("srcset")
            if srcset:
                for candidate in self._parse_srcset(srcset):
                    add_asset(candidate, AssetType.IMAGE)

        # 5. Media <video>, <audio>
        for media in soup.find_all(["video", "audio"]):
            src = media.get("src")
            if src:
                add_asset(src, AssetType.MEDIA)
            poster = media.get("poster")
            if poster:
                add_asset(poster, AssetType.IMAGE)

        # 6. Inline styles with url(...)
        for styled in soup.find_all(style=True):
            style_val = styled.get("style", "")
            for match in CSS_URL_REGEX.finditer(style_val):
                url = match.group(2).strip()
                if url:
                    add_asset(url, AssetType.IMAGE)

        # 7. Internal hyperlinks <a href>
        for a in soup.find_all("a", href=True):
            href = a.get("href")
            norm = self.mapper.normalize_url(href, page_url)
            if norm and self.mapper.is_same_domain(norm):
                if norm not in seen_links:
                    seen_links.add(norm)
                    links.append(norm)

        return assets, links

    def _parse_srcset(self, srcset: str) -> List[str]:
        """Extract URLs from a srcset attribute string."""
        urls = []
        entries = [item.strip() for item in srcset.split(",") if item.strip()]
        for entry in entries:
            parts = entry.split()
            if parts:
                urls.append(parts[0])
        return urls

    def rewrite_html(
        self,
        html_content: str,
        page_url: str,
        page_local_path: str,
        asset_url_map: Dict[str, str],
        page_url_map: Dict[str, str],
    ) -> str:
        """
        Rewrite all HTML links and resources to relative local files.
        """
        soup = BeautifulSoup(html_content, "lxml")

        # 1. Remove <base> tags because they interfere with offline relative paths
        for base in soup.find_all("base"):
            base.decompose()

        # 2. Rewrite <link> hrefs and strip integrity
        for link in soup.find_all("link"):
            if link.has_attr("integrity"):
                del link["integrity"]
            href = link.get("href")
            if href:
                norm = self.mapper.normalize_url(href, page_url)
                if norm in asset_url_map:
                    link["href"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )

        # 3. Rewrite <script> srcs and strip integrity
        for script in soup.find_all("script"):
            if script.has_attr("integrity"):
                del script["integrity"]
            src = script.get("src")
            if src:
                norm = self.mapper.normalize_url(src, page_url)
                if norm in asset_url_map:
                    script["src"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )

        # 4. Rewrite <img> and <source>
        for img in soup.find_all("img"):
            src = img.get("src")
            if src:
                norm = self.mapper.normalize_url(src, page_url)
                if norm in asset_url_map:
                    img["src"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )
            # data-src
            if img.get("data-src"):
                d_norm = self.mapper.normalize_url(img["data-src"], page_url)
                if d_norm in asset_url_map:
                    img["data-src"] = calculate_relative_link(
                        page_local_path, asset_url_map[d_norm]
                    )
            # srcset
            srcset = img.get("srcset")
            if srcset:
                img["srcset"] = self._rewrite_srcset(srcset, page_url, page_local_path, asset_url_map)

        for source in soup.find_all("source"):
            src = source.get("src")
            if src:
                norm = self.mapper.normalize_url(src, page_url)
                if norm in asset_url_map:
                    source["src"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )
            srcset = source.get("srcset")
            if srcset:
                source["srcset"] = self._rewrite_srcset(srcset, page_url, page_local_path, asset_url_map)

        # 5. Rewrite <video>, <audio>
        for media in soup.find_all(["video", "audio"]):
            src = media.get("src")
            if src:
                norm = self.mapper.normalize_url(src, page_url)
                if norm in asset_url_map:
                    media["src"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )
            poster = media.get("poster")
            if poster:
                norm = self.mapper.normalize_url(poster, page_url)
                if norm in asset_url_map:
                    media["poster"] = calculate_relative_link(
                        page_local_path, asset_url_map[norm]
                    )

        # 6. Rewrite inline styles
        for styled in soup.find_all(style=True):
            style_val = styled["style"]
            rewritten_style = self.rewrite_css(
                style_val, page_url, page_local_path, asset_url_map
            )
            styled["style"] = rewritten_style

        # 7. Rewrite internal <a> hyperlinks
        for a in soup.find_all("a", href=True):
            href = a.get("href")
            norm = self.mapper.normalize_url(href, page_url)
            if norm in page_url_map:
                a["href"] = calculate_relative_link(page_local_path, page_url_map[norm])

        return str(soup)

    def _rewrite_srcset(
        self,
        srcset: str,
        page_url: str,
        page_local_path: str,
        asset_url_map: Dict[str, str],
    ) -> str:
        entries = [item.strip() for item in srcset.split(",") if item.strip()]
        new_entries = []
        for entry in entries:
            parts = entry.split()
            if not parts:
                continue
            url = parts[0]
            norm = self.mapper.normalize_url(url, page_url)
            if norm in asset_url_map:
                rel = calculate_relative_link(page_local_path, asset_url_map[norm])
                if len(parts) > 1:
                    new_entries.append(f"{rel} {parts[1]}")
                else:
                    new_entries.append(rel)
            else:
                new_entries.append(entry)
        return ", ".join(new_entries)

    def rewrite_css(
        self,
        css_content: str,
        css_url: str,
        css_local_path: str,
        asset_url_map: Dict[str, str],
    ) -> str:
        """
        Rewrite URLs within CSS files (e.g. background-image: url(...), @font-face, @import).
        """
        def replace_url(match):
            quote = match.group(1)
            raw = match.group(2).strip()
            if raw.startswith("data:"):
                return match.group(0)
            norm = self.mapper.normalize_url(raw, css_url)
            if norm in asset_url_map:
                rel = calculate_relative_link(css_local_path, asset_url_map[norm])
                return f"url({quote}{rel}{quote})"
            return match.group(0)

        # Replace standard url(...)
        result = CSS_URL_REGEX.sub(replace_url, css_content)

        # Replace @import url(...) or @import "..."
        def replace_import(match):
            quote = match.group(1) or '"'
            raw = match.group(2).strip()
            norm = self.mapper.normalize_url(raw, css_url)
            if norm in asset_url_map:
                rel = calculate_relative_link(css_local_path, asset_url_map[norm])
                return f'@import {quote}{rel}{quote}'
            return match.group(0)

        result = CSS_IMPORT_REGEX.sub(replace_import, result)
        return result

    def extract_css_assets(
        self, css_content: str, css_url: str
    ) -> List[Tuple[str, AssetType]]:
        """
        Extract all asset URLs referenced in a CSS file.
        """
        assets = []
        seen = set()

        # url(...)
        for match in CSS_URL_REGEX.finditer(css_content):
            raw = match.group(2).strip()
            if raw.startswith("data:"):
                continue
            norm = self.mapper.normalize_url(raw, css_url)
            if norm and norm not in seen:
                seen.add(norm)
                guessed = guess_asset_type(norm)
                assets.append((norm, guessed))

        # @import
        for match in CSS_IMPORT_REGEX.finditer(css_content):
            raw = match.group(2).strip()
            norm = self.mapper.normalize_url(raw, css_url)
            if norm and norm not in seen:
                seen.add(norm)
                assets.append((norm, AssetType.CSS))

        return assets
