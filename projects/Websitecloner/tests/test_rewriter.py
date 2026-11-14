import pytest
from app.cloner.rewriter import (
    URLMapper,
    LinkRewriter,
    calculate_relative_link,
    guess_asset_type,
    sanitize_filename,
)
from app.cloner.models import AssetType


def test_sanitize_filename():
    assert sanitize_filename("hello:world/test*?.html") == "hello_world_test__.html"
    assert sanitize_filename("normal_file.css") == "normal_file.css"


def test_url_mapper_normalize():
    mapper = URLMapper("https://example.com/sub/")
    assert mapper.normalize_url("/about", "https://example.com/sub/") == "https://example.com/about"
    assert mapper.normalize_url("style.css", "https://example.com/sub/") == "https://example.com/sub/style.css"
    assert mapper.normalize_url("javascript:void(0)", "https://example.com/") == ""
    assert mapper.normalize_url("#anchor", "https://example.com/") == ""


def test_url_mapper_local_path():
    mapper = URLMapper("https://example.com/")
    p1 = mapper.url_to_local_path("https://example.com/style.css", is_html_page=False)
    assert p1 == "style.css"

    p2 = mapper.url_to_local_path("https://example.com/about", is_html_page=True)
    assert p2 == "about.html"

    p3 = mapper.url_to_local_path("https://cdn.external.com/lib.js", is_html_page=False)
    assert p3.startswith("_external/cdn.external.com/")


def test_calculate_relative_link():
    assert calculate_relative_link("index.html", "assets/main.css") == "assets/main.css"
    assert calculate_relative_link("pages/about.html", "assets/main.css") == "../assets/main.css"
    assert calculate_relative_link("pages/sub/deep.html", "pages/about.html") == "../about.html"


def test_guess_asset_type():
    assert guess_asset_type("https://example.com/style.css") == AssetType.CSS
    assert guess_asset_type("https://example.com/app.js") == AssetType.JS
    assert guess_asset_type("https://example.com/photo.png") == AssetType.IMAGE
    assert guess_asset_type("https://example.com/font.woff2") == AssetType.FONT
    assert guess_asset_type("https://example.com/video.mp4") == AssetType.MEDIA


def test_link_rewriter_extract():
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <link rel="stylesheet" href="/css/app.css">
        <script src="/js/bundle.js"></script>
    </head>
    <body>
        <a href="/contact">Contact Us</a>
        <a href="https://external.com">External</a>
        <img src="/img/logo.png" srcset="/img/logo@2x.png 2x">
    </body>
    </html>
    """
    mapper = URLMapper("https://example.com/")
    rewriter = LinkRewriter(mapper)

    assets, links = rewriter.extract_assets_and_links(html, "https://example.com/")

    asset_urls = [a[0] for a in assets]
    assert "https://example.com/css/app.css" in asset_urls
    assert "https://example.com/js/bundle.js" in asset_urls
    assert "https://example.com/img/logo.png" in asset_urls
    assert "https://example.com/img/logo@2x.png" in asset_urls

    # Internal link should be present, external excluded
    assert "https://example.com/contact" in links
    assert "https://external.com" not in links


def test_link_rewriter_rewrite_html():
    html = """
    <html>
    <head>
        <link rel="stylesheet" href="/css/app.css" integrity="sha384-xyz">
        <script src="/js/bundle.js"></script>
    </head>
    <body>
        <a href="/contact">Contact</a>
        <img src="/img/logo.png">
    </body>
    </html>
    """
    mapper = URLMapper("https://example.com/")
    rewriter = LinkRewriter(mapper)

    asset_map = {
        "https://example.com/css/app.css": "css/app.css",
        "https://example.com/js/bundle.js": "js/bundle.js",
        "https://example.com/img/logo.png": "img/logo.png",
    }
    page_map = {
        "https://example.com/contact": "contact.html",
    }

    rewritten = rewriter.rewrite_html(
        html,
        page_url="https://example.com/",
        page_local_path="index.html",
        asset_url_map=asset_map,
        page_url_map=page_map,
    )

    assert 'href="css/app.css"' in rewritten
    assert 'src="js/bundle.js"' in rewritten
    assert 'src="img/logo.png"' in rewritten
    assert 'href="contact.html"' in rewritten
    assert "integrity=" not in rewritten


def test_css_rewriting():
    css = """
    @import url("theme.css");
    body {
        background: url('/images/bg.jpg');
    }
    """
    mapper = URLMapper("https://example.com/assets/css/style.css")
    rewriter = LinkRewriter(mapper)

    asset_map = {
        "https://example.com/assets/css/theme.css": "assets/css/theme.css",
        "https://example.com/images/bg.jpg": "images/bg.jpg",
    }

    rewritten = rewriter.rewrite_css(
        css,
        css_url="https://example.com/assets/css/style.css",
        css_local_path="assets/css/style.css",
        asset_url_map=asset_map,
    )

    assert 'theme.css' in rewritten
    assert '../../images/bg.jpg' in rewritten
