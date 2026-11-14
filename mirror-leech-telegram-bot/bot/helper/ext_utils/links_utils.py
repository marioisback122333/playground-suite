from re import match as re_match


def is_magnet(url: str):
    if not isinstance(url, str):
        return False
    return bool(
        re_match(
            r"^magnet:\?.*xt=urn:(btih|btmh):([a-zA-Z0-9]{32,40}|[a-z2-7]{32}).*", url
        )
    )


def is_url(url: str):
    if not isinstance(url, str):
        return False
    return bool(
        re_match(
            r"^(?!\/)(rtmps?:\/\/|mms:\/\/|rtsp:\/\/|https?:\/\/|ftp:\/\/)?([^\/:]+:[^\/@]+@)?(www\.)?(?=[^\/:\s]+\.[^\/:\s]+)([^\/:\s]+\.[^\/:\s]+)(:\d+)?(\/[^#\s]*[\s\S]*)?(\?[^#\s]*)?(#.*)?$",
            url,
        )
    )


def is_gdrive_link(url: str):
    if not isinstance(url, str):
        return False
    return (
        "drive.google.com" in url
        or "drive.usercontent.google.com" in url
        or "docs.google.com" in url
    )


def is_telegram_link(url: str):
    return bool(isinstance(url, str) and url.startswith(("https://t.me/", "tg://openmessage?user_id=")))


def is_share_link(url: str):
    if not isinstance(url, str):
        return False
    return bool(
        re_match(
            r"https?:\/\/.+\.gdtot\.\S+|https?:\/\/(filepress|filebee|appdrive|gdflix)\.\S+",
            url,
        )
    )


def is_rclone_path(path: str):
    if not isinstance(path, str):
        return False
    return bool(
        re_match(
            r"^(mt:)?(?!(magnet:|sa:|tp:))(?![- ])[a-zA-Z0-9_\. -]+(?<! ):(?!.*\/\/).*$|^rcl$",
            path,
        )
    )


def is_gdrive_id(id_: str):
    if not isinstance(id_, str):
        return False
    return bool(
        re_match(
            r"^(tp:|sa:|mt:)?(?:[a-zA-Z0-9-_]{33}|[a-zA-Z0-9_-]{19})$|^gdl$|^(tp:|mt:)?root$",
            id_,
        )
    )


def is_tldv_link(url: str):
    if not isinstance(url, str):
        return False
    return bool(
        re_match(
            r"^https?://(?:app\.)?tldv\.io/(?:app/meetings|watch)/[a-zA-Z0-9]+",
            url,
        )
    )


# Domains that must be handled by yt-dlp (aria2 cannot download them properly)
YTDL_REQUIRED_DOMAINS = [
    # YouTube and its variants
    "youtube.com", "youtu.be",
    # Popular video/streaming sites
    "twitch.tv",
    "dailymotion.com", "dai.ly",
    "vimeo.com",
    "twitter.com", "x.com", "t.co",
    "instagram.com",
    "tiktok.com",
    "facebook.com", "fb.watch",
    "reddit.com", "v.redd.it",
    "bilibili.com", "b23.tv",
    "nicovideo.jp", "nico.ms",
    "soundcloud.com",
    "mixcloud.com",
    "ok.ru",
    "vk.com",
    "coub.com",
    "rumble.com",
    "odysee.com", "lbry.tv",
    "bitchute.com",
]


def is_ytdl_link(url: str) -> bool:
    """Returns True if this URL must be handled by yt-dlp (not aria2)."""
    from urllib.parse import urlparse
    try:
        domain = urlparse(url).hostname or ""
        domain = domain.lower().removeprefix("www.")
        if not domain:
            return False
        if "peertube" in domain:
            return True
        return any(
            domain == d or domain.endswith("." + d)
            for d in YTDL_REQUIRED_DOMAINS
        )
    except Exception:
        return False


def is_coom_link(url: str) -> bool:
    """Returns True if the URL is supported by coom-dl (Coomer, Kemono, Erome, Fapello)."""
    if not isinstance(url, str):
        return False
    from urllib.parse import urlparse
    try:
        domain = (urlparse(url).hostname or "").lower().removeprefix("www.")
        if not domain:
            return False
        coom_domains = (
            "coomer.su",
            "coomer.st",
            "coomer.party",
            "kemono.su",
            "kemono.cr",
            "kemono.party",
            "erome.com",
            "fapello.com",
            "cum.st",
            "onlyhaven.com",
            "hotleak.vip",
            "hotleak.com",
        )
        return any(domain == d or domain.endswith("." + d) for d in coom_domains)
    except Exception:
        return False


def is_gdl_link(url: str) -> bool:
    """Returns True if the URL is supported by gallery-dl (Bunkr, Cyberdrop, Pixiv, etc.)."""
    if not isinstance(url, str):
        return False
    from urllib.parse import urlparse
    try:
        domain = (urlparse(url).hostname or "").lower().removeprefix("www.")
        if not domain:
            return False
        gdl_domains = (
            "bunkr.cr",
            "bunkr.si",
            "bunkr.is",
            "bunkr.site",
            "bunkr.black",
            "bunkr.cat",
            "bunkr.pk",
            "bunkr.to",
            "bunkr.ac",
            "bunkr.ru",
            "bunkrr.su",
            "bunkr.media",
            "bunkr.ws",
            "bunkr.se",
            "cyberdrop.me",
            "cyberdrop.cr",
            "cyberdrop.to",
            "cyberdrop.ch",
            "simpcity.su",
            "saint2.su",
            "saint2.cr",
            "saint2.pk",
            "pixiv.net",
            "danbooru.donmai.us",
            "gelbooru.com",
            "deviantart.com",
            "artstation.com",
        )
        return any(domain == d or domain.endswith("." + d) for d in gdl_domains)
    except Exception:
        return False


