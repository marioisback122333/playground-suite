"""
Social footprint and multi-platform username presence reconnaissance module.
Expanded cross-platform coverage across 25+ developer, social, media, and gaming platforms.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request

PLATFORMS = [
    # Developer Platforms
    {
        "name": "GitHub",
        "category": "Developer",
        "url": "https://github.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "GitLab",
        "category": "Developer",
        "url": "https://gitlab.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Bitbucket",
        "category": "Developer",
        "url": "https://bitbucket.org/{}/",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "PyPI",
        "category": "Developer",
        "url": "https://pypi.org/user/{}/",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "DockerHub",
        "category": "Developer",
        "url": "https://hub.docker.com/v2/users/{}/",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Dev.to",
        "category": "Developer",
        "url": "https://dev.to/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "HackerNews",
        "category": "Developer",
        "url": "https://news.ycombinator.com/user?id={}",
        "check_type": "body_not_contains",
        "not_contains": "No such user.",
        "valid_status": [200],
    },
    {
        "name": "LeetCode",
        "category": "Developer",
        "url": "https://leetcode.com/{}/",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Codeforces",
        "category": "Developer",
        "url": "https://codeforces.com/profile/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Kaggle",
        "category": "Developer",
        "url": "https://www.kaggle.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    # Social & Blogging
    {
        "name": "Reddit",
        "category": "Social",
        "url": "https://www.reddit.com/user/{}/about.json",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Medium",
        "category": "Writing",
        "url": "https://medium.com/@{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Substack",
        "category": "Writing",
        "url": "https://{}.substack.com",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Keybase",
        "category": "Identity",
        "url": "https://keybase.io/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Gravatar",
        "category": "Identity",
        "url": "https://en.gravatar.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Wikipedia",
        "category": "Social",
        "url": "https://en.wikipedia.org/wiki/User:{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Telegram",
        "category": "Social",
        "url": "https://t.me/{}",
        "check_type": "body_not_contains",
        "not_contains": "If you have <strong>Telegram</strong>, you can contact",
        "valid_status": [200],
    },
    {
        "name": "Pinterest",
        "category": "Social",
        "url": "https://www.pinterest.com/{}/",
        "check_type": "status_code",
        "valid_status": [200],
    },
    # Media & Gaming
    {
        "name": "Twitch",
        "category": "Streaming",
        "url": "https://www.twitch.tv/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Steam",
        "category": "Gaming",
        "url": "https://steamcommunity.com/id/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Chess.com",
        "category": "Gaming",
        "url": "https://www.chess.com/member/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Spotify",
        "category": "Media",
        "url": "https://open.spotify.com/user/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "SoundCloud",
        "category": "Media",
        "url": "https://soundcloud.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Vimeo",
        "category": "Media",
        "url": "https://vimeo.com/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
    {
        "name": "Pastebin",
        "category": "Publishing",
        "url": "https://pastebin.com/u/{}",
        "check_type": "status_code",
        "valid_status": [200],
    },
]


@dataclass
class PlatformProfile:
    platform: str
    url: str
    exists: bool
    category: str = "General"
    status_code: Optional[int] = None
    error: Optional[str] = None


@dataclass
class UsernameReconResult:
    username: str
    total_checked: int = 0
    found_count: int = 0
    profiles: List[PlatformProfile] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "username": self.username,
            "total_checked": self.total_checked,
            "found_count": self.found_count,
            "profiles": [
                {
                    "platform": p.platform,
                    "url": p.url,
                    "category": p.category,
                    "exists": p.exists,
                    "status_code": p.status_code,
                    "error": p.error,
                }
                for p in self.profiles
            ],
        }


class UsernameRecon:
    """Checks for target username existence across diverse developer & social platforms."""

    def __init__(self, timeout: float = 3.0, max_threads: int = 10):
        self.timeout = timeout
        self.max_threads = max_threads

    def check_platform(self, username: str, platform_info: Dict[str, Any]) -> PlatformProfile:
        url = platform_info["url"].format(username)
        name = platform_info["name"]
        category = platform_info.get("category", "General")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
            "Accept-Language": "en-US,en;q=0.5",
        }
        req = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status = resp.status
                body = resp.read().decode("utf-8", errors="ignore")

                check_type = platform_info.get("check_type", "status_code")
                if check_type == "status_code":
                    exists = status in platform_info.get("valid_status", [200])
                elif check_type == "body_not_contains":
                    exists = (status == 200) and (platform_info["not_contains"] not in body)
                else:
                    exists = (status == 200)

                return PlatformProfile(
                    platform=name,
                    url=url,
                    category=category,
                    exists=exists,
                    status_code=status
                )

        except urllib.error.HTTPError as e:
            if e.code == 404:
                return PlatformProfile(platform=name, url=url, category=category, exists=False, status_code=404)
            return PlatformProfile(
                platform=name,
                url=url,
                category=category,
                exists=False,
                status_code=e.code,
                error=str(e)
            )
        except Exception as e:
            return PlatformProfile(platform=name, url=url, category=category, exists=False, error=str(e))

    def scan(self, username: str, platforms: Optional[List[Dict[str, Any]]] = None) -> UsernameReconResult:
        clean_user = username.lstrip("@").strip()
        target_platforms = platforms or PLATFORMS
        profiles: List[PlatformProfile] = []

        with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
            future_to_plat = {
                executor.submit(self.check_platform, clean_user, plat): plat
                for plat in target_platforms
            }
            for future in as_completed(future_to_plat):
                res = future.result()
                profiles.append(res)

        profiles.sort(key=lambda p: p.platform)
        found_count = sum(1 for p in profiles if p.exists)

        return UsernameReconResult(
            username=clean_user,
            total_checked=len(profiles),
            found_count=found_count,
            profiles=profiles,
        )
