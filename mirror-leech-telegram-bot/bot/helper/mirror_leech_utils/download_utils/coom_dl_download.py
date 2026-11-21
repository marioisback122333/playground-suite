import asyncio
import errno
from collections import defaultdict
import os
import re
import socket
import time
from email.utils import parsedate_to_datetime
from math import ceil
from html import unescape
from logging import ERROR, Handler, getLogger
from os import listdir, rename, walk, path as ospath
import base64
import json
import shutil
from secrets import token_urlsafe
from shutil import move as shmove, rmtree as shrmtree
from urllib.parse import urlparse, parse_qs

import httpx
import aiofiles

try:
    import gallery_dl.config as gdl_config
    from gallery_dl.job import DownloadJob
    from gallery_dl.output import NullOutput
except ImportError:
    gdl_config = None
    DownloadJob = None
    NullOutput = object

from .... import DOWNLOAD_DIR, task_dict, task_dict_lock
from ...ext_utils.bot_utils import async_to_sync, sync_to_async
from ...ext_utils.files_utils import clean_download
from ...ext_utils.large_file_staging import (
    GIB,
    StagingError,
    check_staging_space,
    is_staged,
    reserve_staging,
    staging_root,
)
from ...ext_utils.task_manager import check_download_space, check_running_tasks, stop_duplicate_check
from ...mirror_leech_utils.status_utils.queue_status import QueueStatus
from ...telegram_helper.message_utils import send_status_message
from ..status_utils.coom_dl_status import CoomDLStatus
from .coom_task_manager import CoomTaskManager, generate_task_id

LOGGER = getLogger(__name__)


def sanitize_filename(name: str) -> str:
    name = unescape(name or "file")
    name = name.replace("\0", "")
    while ".." in name:
        name = name.replace("..", "")
    name = name.replace("/", "_").replace("\\", "_")
    name = re.sub(r'[\\/*?:"<>|]', "_", name).strip()
    name = name.lstrip("._ ")
    return name or "file"


VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".wmv", ".ts"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".svg"}


RATE_LIMIT_COOLDOWN = 120
MAX_RATE_LIMIT_RETRIES = 3
MAX_AUTOMATIC_COOLDOWN = 1800
MEDIA_START_INTERVAL = 2
MEDIA_SLOW_INTERVAL = 8
MEDIA_URL = re.compile(r"https?://[^\s'\"]+")
HLS_HEADER = re.compile(rb"^(.*?\[trace\]) header='(.*)'\r?\n$")
HLS_429_STATUS = re.compile(rb"HTTP/\S+ 429(?:\s|$)", re.I)
HLS_RATE_LIMIT = re.compile(rb"\b(?:HTTP(?: error)?\s+|Server returned\s+)429\b|too many requests", re.I)
HLS_SEGMENT_FAILURE = re.compile(rb"Failed to open (?:an initialization section|segment)|failed too many times, skipping", re.I)


class MediaRateLimitError(RuntimeError):
    def __init__(self, retry_after=None, *, status=429):
        self.status = status
        self.delay = None
        if retry_after is not None:
            try:
                self.delay = max(1, min(int(retry_after), 10 ** 12))
            except (TypeError, ValueError):
                try:
                    retry_time = parsedate_to_datetime(retry_after).timestamp()
                    self.delay = max(1, ceil(retry_time - time.time()))
                except (TypeError, ValueError, OverflowError, OSError):
                    pass
        delay = self.delay if self.delay is not None else RATE_LIMIT_COOLDOWN
        super().__init__(
            f"Media server requested a cooldown (HTTP {status}). Wait at least {delay} seconds "
            "before using /coomresume. Your checkpoint is preserved."
        )


class MediaHost:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.retry_at = 0.0
        self.next_start = 0.0
        self.slow_until = 0.0


MEDIA_HOSTS = defaultdict(MediaHost)
ACTIVE_COOM_TASKS = set()


class CoomDLExtractor:
    COOMER_DOMAINS = ["https://coomer.st", "https://coomer.su", "https://coomer.party"]
    KEMONO_DOMAINS = ["https://kemono.cr", "https://kemono.su", "https://kemono.party"]

    HEADERS = {
        "Accept": "text/css",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
    }

    @classmethod
    def parse_url(cls, url: str):
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        path = parsed.path.strip("/")
        parts = path.split("/")

        is_coomer = any(d in host for d in ("coomer.su", "coomer.st", "coomer.party"))
        is_kemono = any(d in host for d in ("kemono.su", "kemono.cr", "kemono.party"))
        is_cum = any(d in host for d in ("cum.st", "onlyhaven.com"))
        is_erome = "erome.com" in host
        is_fapello = "fapello.com" in host
        is_hotleak = any(d in host for d in ("hotleak.vip", "hotleak.com"))

        if is_hotleak:
            user = parts[0] if len(parts) > 0 else ""
            filter_type = ""
            post_id = ""
            is_single = False
            if len(parts) > 1:
                sec = parts[1].lower()
                if sec in ("video", "videos"):
                    if len(parts) > 2 and parts[2].isdigit():
                        post_id = parts[2]
                        is_single = True
                        filter_type = "videos"
                    else:
                        filter_type = "videos"
                elif sec in ("photo", "photos"):
                    if len(parts) > 2 and parts[2].isdigit():
                        post_id = parts[2]
                        is_single = True
                        filter_type = "images"
                    else:
                        filter_type = "images"
                elif parts[1].isdigit():
                    post_id = parts[1]
                    is_single = True
            return {
                "type": "hotleak",
                "user": user,
                "post_id": post_id,
                "filter_type": filter_type,
                "is_single_post": is_single,
            }

        if is_cum:
            query = parse_qs(parsed.query)
            pptype = query.get("pptype", [""])[0] or query.get("type", [""])[0]
            filter_type = pptype.lower() if pptype.lower() in ("videos", "photos", "audio") else ""

            if parts and parts[0] == "creators":
                service = parts[1] if len(parts) > 1 else ""
                user = parts[2] if len(parts) > 2 else ""
                post_id = parts[4] if len(parts) > 4 and parts[3] == "post" else ""
            elif parts and parts[0] == "post":
                service = ""
                user = ""
                post_id = parts[1] if len(parts) > 1 else ""
            else:
                service = parts[0] if len(parts) > 0 else ""
                user = parts[2] if len(parts) > 2 and parts[1] == "user" else ""
                post_id = parts[4] if len(parts) > 4 and parts[3] == "post" else ""

            return {
                "type": "cum",
                "service": service,
                "user": user,
                "post_id": post_id,
                "filter_type": filter_type,
                "is_single_post": bool(post_id),
            }
        elif is_coomer or is_kemono:
            # Expected format: {service}/user/{user_id} or {service}/user/{user_id}/post/{post_id}
            service = parts[0] if len(parts) > 0 else ""
            user = parts[2] if len(parts) > 2 and parts[1] == "user" else ""
            post_id = parts[4] if len(parts) > 4 and parts[3] == "post" else ""
            return {
                "type": "coomer" if is_coomer else "kemono",
                "service": service,
                "user": user,
                "post_id": post_id,
                "is_single_post": bool(post_id),
            }
        elif is_erome:
            album_id = parts[1] if len(parts) > 1 and parts[0] == "a" else ""
            user = parts[0] if len(parts) == 1 else ""
            return {
                "type": "erome",
                "album_id": album_id,
                "user": user,
                "is_single_post": bool(album_id),
            }
        elif is_fapello:
            user = parts[0] if len(parts) > 0 else ""
            post_id = parts[1] if len(parts) > 1 else ""
            return {
                "type": "fapello",
                "user": user,
                "post_id": post_id,
                "is_single_post": bool(post_id),
            }

        return {"type": "unknown", "is_single_post": False}

    async def analyze(self, url: str) -> dict:
        info = self.parse_url(url)
        site_type = info.get("type")
        service = info.get("service") or ""
        user = info.get("user") or ""
        post_id = info.get("post_id") or ""
        is_single = info.get("is_single_post", False)

        result = {
            "type": site_type,
            "url": url,
            "service": service,
            "user": user,
            "creator": user or "Unknown",
            "is_single_post": is_single,
            "total_posts": 1 if is_single else 0,
            "total_videos": 0,
            "total_images": 0,
            "total_files": 0,
            "total_pages": 1,
            "title": "",
        }

        client_kwargs = {
            "headers": self.HEADERS,
            "timeout": 15.0,
            "follow_redirects": True,
        }

        async with httpx.AsyncClient(**client_kwargs) as client:
            if site_type == "cum":
                if is_single:
                    try:
                        api_url = f"https://cum.st/api/v1/{service}/user/{user}/post/{post_id}" if service and user else f"https://cum.st/api/v1/post/{post_id}"
                        r = await client.get(api_url)
                        if r.status_code == 200:
                            post = r.json()
                            result["title"] = post.get("title") or f"Post {post_id}"
                            atts = post.get("attachments") or []
                            vids = sum(1 for a in atts if a.get("kind") == "video" or (a.get("originalFilename") or "").endswith(tuple(VIDEO_EXTS)))
                            imgs = sum(1 for a in atts if a.get("kind") == "image" or (a.get("originalFilename") or "").endswith(tuple(IMAGE_EXTS)))
                            result["total_videos"] = vids
                            result["total_images"] = imgs
                            result["total_files"] = len(atts)
                    except Exception as e:
                        LOGGER.debug(f"cum.st analyze single post error: {e}")
                else:
                    try:
                        prof_fut = client.get(f"https://cum.st/api/v1/{service}/user/{user}/profile")
                        all_fut = client.get(f"https://cum.st/api/v1/{service}/user/{user}/posts?o=0")
                        vid_fut = client.get(f"https://cum.st/api/v1/{service}/user/{user}/posts?type=videos&o=0")
                        img_fut = client.get(f"https://cum.st/api/v1/{service}/user/{user}/posts?type=photos&o=0")

                        prof_res, all_res, vid_res, img_res = await asyncio.gather(
                            prof_fut, all_fut, vid_fut, img_fut, return_exceptions=True
                        )

                        if not isinstance(prof_res, Exception) and prof_res.status_code == 200:
                            prof_data = prof_res.json()
                            result["creator"] = prof_data.get("displayName") or prof_data.get("name") or user

                        total_posts = 0
                        if not isinstance(all_res, Exception) and all_res.status_code == 200:
                            total_posts = all_res.json().get("total", 0)

                        total_vids = 0
                        total_vid_posts = 0
                        if not isinstance(vid_res, Exception) and vid_res.status_code == 200:
                            vid_data = vid_res.json()
                            total_vid_posts = vid_data.get("total", 0)
                            sample_vid_posts = vid_data.get("posts", [])
                            if isinstance(sample_vid_posts, list) and len(sample_vid_posts) > 0:
                                sample_vids = sum(
                                    sum(1 for a in p.get("attachments", []) if a.get("kind") == "video" or (a.get("originalFilename") or "").endswith(tuple(VIDEO_EXTS)))
                                    for p in sample_vid_posts
                                )
                                ratio_vids = sample_vids / len(sample_vid_posts)
                                total_vids = max(sample_vids, int(total_vid_posts * ratio_vids))
                            else:
                                total_vids = total_vid_posts

                        total_imgs = 0
                        total_img_posts = 0
                        if not isinstance(img_res, Exception) and img_res.status_code == 200:
                            img_data = img_res.json()
                            total_img_posts = img_data.get("total", 0)
                            sample_img_posts = img_data.get("posts", [])
                            if isinstance(sample_img_posts, list) and len(sample_img_posts) > 0:
                                sample_imgs = sum(
                                    sum(1 for a in p.get("attachments", []) if a.get("kind") == "image" or (a.get("originalFilename") or "").endswith(tuple(IMAGE_EXTS)))
                                    for p in sample_img_posts
                                )
                                ratio_imgs = sample_imgs / len(sample_img_posts)
                                total_imgs = max(sample_imgs, int(total_img_posts * ratio_imgs))
                            else:
                                total_imgs = total_img_posts

                        result["total_posts"] = total_posts
                        result["total_video_posts"] = total_vid_posts
                        result["total_image_posts"] = total_img_posts
                        result["total_videos"] = total_vids
                        result["total_images"] = total_imgs
                        result["total_files"] = total_vids + total_imgs
                        result["total_pages"] = max(1, (total_posts + 49) // 50)
                    except Exception as e:
                        LOGGER.debug(f"cum.st analyze error: {e}")

            elif site_type in ("coomer", "kemono"):
                domains = self.COOMER_DOMAINS if site_type == "coomer" else self.KEMONO_DOMAINS
                if is_single:
                    for base in domains:
                        try:
                            r = await client.get(f"{base}/api/v1/{service}/user/{user}/post/{post_id}")
                            if r.status_code == 200:
                                post = (r.json().get("post") or r.json())
                                result["title"] = post.get("title") or f"Post {post_id}"
                                result["creator"] = post.get("user") or user
                                items = self._parse_post_media(post, base, "all")
                                result["total_videos"] = sum(1 for it in items if any(it["filename"].endswith(ext) for ext in VIDEO_EXTS))
                                result["total_images"] = sum(1 for it in items if any(it["filename"].endswith(ext) for ext in IMAGE_EXTS))
                                result["total_files"] = len(items)
                                break
                        except Exception:
                            continue
                else:
                    for base in domains:
                        try:
                            prof_resp = await client.get(f"{base}/api/v1/{service}/user/{user}/profile")
                            posts_resp = await client.get(f"{base}/api/v1/{service}/user/{user}/posts?o=0")
                            if prof_resp.status_code == 200:
                                prof = prof_resp.json()
                                result["creator"] = prof.get("name") or user
                                result["total_posts"] = prof.get("post_count") or 0
                            if posts_resp.status_code == 200:
                                sample_posts = posts_resp.json()
                                if isinstance(sample_posts, list):
                                    sample_items = []
                                    for p in sample_posts:
                                        sample_items.extend(self._parse_post_media(p, base, "all"))
                                    sample_vids = sum(1 for it in sample_items if any(it["filename"].endswith(ext) for ext in VIDEO_EXTS))
                                    sample_imgs = sum(1 for it in sample_items if any(it["filename"].endswith(ext) for ext in IMAGE_EXTS))
                                    if result["total_posts"] == 0:
                                        result["total_posts"] = len(sample_posts)
                                    if len(sample_posts) > 0 and result["total_posts"] > len(sample_posts):
                                        ratio = result["total_posts"] / len(sample_posts)
                                        result["total_videos"] = int(sample_vids * ratio)
                                        result["total_images"] = int(sample_imgs * ratio)
                                    else:
                                        result["total_videos"] = sample_vids
                                        result["total_images"] = sample_imgs
                                    result["total_files"] = result["total_videos"] + result["total_images"]
                            result["total_pages"] = max(1, (result["total_posts"] + 49) // 50)
                            break
                        except Exception:
                            continue

            elif site_type == "erome":
                try:
                    ext_data = await self._extract_erome(url, info, "all")
                    result["title"] = ext_data.get("title", "")
                    items = ext_data.get("items", [])
                    result["total_videos"] = sum(1 for it in items if any(it["filename"].endswith(ext) for ext in VIDEO_EXTS))
                    result["total_images"] = sum(1 for it in items if any(it["filename"].endswith(ext) for ext in IMAGE_EXTS))
                    result["total_files"] = len(items)
                except Exception as e:
                    LOGGER.debug(f"erome analyze error: {e}")

            elif site_type == "hotleak":
                try:
                    if is_single:
                        r = await client.get(url, headers={"User-Agent": self.HEADERS["User-Agent"]})
                        if r.status_code == 200:
                            html_text = r.text
                            title_m = re.search(r'<title>(.*?)</title>', html_text)
                            title = title_m.group(1).split("OnlyFans")[0].strip() if title_m else f"Hotleak {post_id}"
                            result["title"] = title
                            result["creator"] = user
                            is_vid = "video" in url.lower() or bool(re.findall(r'data-video=[\"\']([^\"\']+)[\"\']', html_text))
                            result["total_videos"] = 1 if is_vid else 0
                            result["total_images"] = 0 if is_vid else 1
                            result["total_files"] = 1
                    else:
                        profile_url = f"https://hotleak.vip/{user}"
                        r = await client.get(profile_url, headers={"User-Agent": self.HEADERS["User-Agent"]})
                        if r.status_code == 200:
                            html_text = r.text
                            title_m = re.search(r'<title>(.*?)(?:aka|OnlyFans|leaked)', html_text, re.IGNORECASE)
                            creator_name = title_m.group(1).strip() if title_m else user
                            result["creator"] = creator_name or user

                            def parse_cnt(pat):
                                m = re.search(pat, html_text, re.IGNORECASE)
                                if not m:
                                    return 0
                                val_str = m.group(1).strip().upper()
                                if "K" in val_str:
                                    try:
                                        return int(float(val_str.replace("K", "")) * 1000)
                                    except ValueError:
                                        return 0
                                try:
                                    return int(val_str.replace(",", ""))
                                except ValueError:
                                    return 0

                            vids = parse_cnt(r'id="videos-tab"[^>]*>Videos\s*\(([^)]+)\)')
                            imgs = parse_cnt(r'id="photos-tab"[^>]*>Photos\s*\(([^)]+)\)')
                            total_all = parse_cnt(r'id="all-tab"[^>]*>All\s*\(([^)]+)\)')

                            result["total_videos"] = vids
                            result["total_images"] = imgs
                            result["total_files"] = total_all or (vids + imgs)
                            result["total_posts"] = total_all or (vids + imgs)
                            result["total_pages"] = max(1, (result["total_files"] + 47) // 48)
                except Exception as e:
                    LOGGER.debug(f"hotleak analyze error: {e}")

        return result

    async def extract(self, url: str, max_posts: int = 0, media_filter: str = "all") -> dict:
        info = self.parse_url(url)
        site_type = info.get("type")

        media_filter = (media_filter or "all").lower().strip()
        if media_filter in ("video", "vid"):
            media_filter = "videos"
        elif media_filter in ("image", "img", "photo", "photos"):
            media_filter = "images"
        elif media_filter not in ("videos", "images"):
            media_filter = "all"

        if media_filter == "all" and info.get("filter_type"):
            media_filter = info["filter_type"]

        if site_type in ("coomer", "kemono"):
            return await self._extract_coomer_kemono(info, max_posts, media_filter)
        elif site_type == "cum":
            return await self._extract_cum(info, max_posts, media_filter)
        elif site_type == "erome":
            return await self._extract_erome(url, info, media_filter)
        elif site_type == "hotleak":
            return await self._extract_hotleak(url, info, max_posts, media_filter)
        else:
            return {"creator": "Unknown", "folder": "Media", "items": [], "count": 0}

    async def _extract_coomer_kemono(self, info: dict, max_posts: int, media_filter: str = "all") -> dict:
        domains = self.COOMER_DOMAINS if info["type"] == "coomer" else self.KEMONO_DOMAINS
        service = info["service"]
        user = info["user"]
        post_id = info["post_id"]
        is_single = info["is_single_post"]

        site_name = "Coomer" if info["type"] == "coomer" else "Kemono"
        client_kwargs = {
            "headers": self.HEADERS,
            "timeout": 20.0,
            "follow_redirects": True,
        }

        async with httpx.AsyncClient(**client_kwargs) as client:
            for base_url in domains:
                try:
                    if is_single:
                        api_url = f"{base_url}/api/v1/{service}/user/{user}/post/{post_id}"
                        resp = await client.get(api_url)
                        if resp.status_code != 200:
                            continue
                        data = resp.json()
                        post = data.get("post") or data
                        if not isinstance(post, dict):
                            continue

                        creator = post.get("user") or user
                        published = (post.get("published") or "").split("T")[0]
                        title = post.get("title") or f"Post {post_id}"
                        folder = f"[{site_name}] {sanitize_filename(creator)} - {sanitize_filename(title[:40])}"
                        if media_filter != "all":
                            folder += f" ({media_filter.capitalize()})"

                        items = self._parse_post_media(post, base_url, media_filter)
                        return {
                            "creator": creator,
                            "title": title,
                            "folder": folder,
                            "items": items,
                            "count": len(items),
                        }
                    else:
                        # Full creator profile scraping with concurrent pagination
                        creator = user
                        post_count = 0
                        try:
                            prof_resp = await client.get(f"{base_url}/api/v1/{service}/user/{user}/profile")
                            if prof_resp.status_code == 200:
                                prof_data = prof_resp.json()
                                creator = prof_data.get("name") or user
                                post_count = prof_data.get("post_count") or 0
                        except Exception:
                            pass

                        # Fetch first page (o=0)
                        first_resp = await client.get(f"{base_url}/api/v1/{service}/user/{user}/posts?o=0")
                        if first_resp.status_code != 200:
                            continue
                        first_batch = first_resp.json()
                        if isinstance(first_batch, dict):
                            first_batch = first_batch.get("posts", [])
                        if not isinstance(first_batch, list) or not first_batch:
                            continue

                        all_posts = list(first_batch)
                        if creator == user and first_batch[0].get("user"):
                            creator = first_batch[0]["user"]

                        # Check if more pages need to be fetched
                        need_more = (max_posts <= 0 or max_posts > len(all_posts)) and len(first_batch) >= 50
                        if need_more:
                            total_target = max_posts if max_posts > 0 else (post_count if post_count > 0 else 0)
                            if total_target > 50:
                                offsets = list(range(50, total_target, 50))
                                sem = asyncio.Semaphore(5)

                                async def fetch_offset(off):
                                    for retry in range(3):
                                        try:
                                            async with sem:
                                                r = await client.get(f"{base_url}/api/v1/{service}/user/{user}/posts?o={off}", timeout=20.0)
                                                if r.status_code == 200:
                                                    data = r.json()
                                                    if isinstance(data, dict):
                                                        data = data.get("posts", [])
                                                    if isinstance(data, list):
                                                        return data
                                        except Exception:
                                            await asyncio.sleep(0.4 * (retry + 1))
                                    return []

                                batches = await asyncio.gather(*[fetch_offset(off) for off in offsets])
                                for b in batches:
                                    if b:
                                        all_posts.extend(b)
                            else:
                                # Unknown post_count: fetch in concurrent windows of 5 pages
                                curr_off = 50
                                sem = asyncio.Semaphore(5)
                                while True:
                                    window_offsets = [curr_off + (i * 50) for i in range(5)]
                                    if max_posts > 0:
                                        window_offsets = [o for o in window_offsets if o < max_posts]
                                        if not window_offsets:
                                            break

                                    async def fetch_off_win(off):
                                        try:
                                            async with sem:
                                                r = await client.get(f"{base_url}/api/v1/{service}/user/{user}/posts?o={off}", timeout=20.0)
                                                if r.status_code == 200:
                                                    data = r.json()
                                                    if isinstance(data, dict):
                                                        data = data.get("posts", [])
                                                    if isinstance(data, list):
                                                        return (off, data)
                                        except Exception:
                                            pass
                                        return (off, [])

                                    results = await asyncio.gather(*[fetch_off_win(o) for o in window_offsets])
                                    results.sort(key=lambda x: x[0])
                                    stop_window = False
                                    for off, b in results:
                                        if not b:
                                            stop_window = True
                                            break
                                        all_posts.extend(b)
                                        if len(b) < 50:
                                            stop_window = True
                                            break
                                        if max_posts > 0 and len(all_posts) >= max_posts:
                                            stop_window = True
                                            break
                                    if stop_window:
                                        break
                                    curr_off += 250

                        if max_posts > 0 and len(all_posts) > max_posts:
                            all_posts = all_posts[:max_posts]

                        folder = f"[{site_name}] {sanitize_filename(creator)}"
                        if media_filter != "all":
                            folder += f" ({media_filter.capitalize()})"

                        all_items = []
                        seen_urls = set()
                        for p in all_posts:
                            for item in self._parse_post_media(p, base_url, media_filter):
                                if item["url"] not in seen_urls:
                                    seen_urls.add(item["url"])
                                    all_items.append(item)

                        return {
                            "creator": creator,
                            "title": f"{creator} Profile",
                            "folder": folder,
                            "items": all_items,
                            "count": len(all_items),
                        }
                except Exception as e:
                    LOGGER.debug(f"CoomDLExtractor error with {base_url}: {e}")
                    continue

        return {"creator": user or "Unknown", "folder": f"[{site_name}] {user}", "items": [], "count": 0}

    def _parse_post_media(self, post: dict, base_url: str, media_filter: str = "all") -> list:
        items = []
        post_id = str(post.get("id") or "")
        published = (post.get("published") or "").split("T")[0]
        data_base = f"{base_url}/data"

        def is_match(fname: str) -> bool:
            if media_filter == "all":
                return True
            ext = ospath.splitext(fname)[1].lower()
            if media_filter == "videos":
                return ext in VIDEO_EXTS
            elif media_filter == "images":
                return ext in IMAGE_EXTS
            return True

        # Main file
        main_file = post.get("file")
        if isinstance(main_file, dict) and main_file.get("path"):
            path = main_file["path"]
            name = main_file.get("name") or ospath.basename(path)
            if is_match(name):
                items.append({
                    "url": f"{data_base}{path}",
                    "filename": sanitize_filename(name),
                    "post_id": post_id,
                    "published": published,
                })

        # Attachments
        attachments = post.get("attachments") or []
        for att in attachments:
            if isinstance(att, dict) and att.get("path"):
                path = att["path"]
                name = att.get("name") or ospath.basename(path)
                if is_match(name):
                    items.append({
                        "url": f"{data_base}{path}",
                        "filename": sanitize_filename(name),
                        "post_id": post_id,
                        "published": published,
                    })

        return items

    async def _extract_cum(self, info: dict, max_posts: int, media_filter: str = "all") -> dict:
        service = info.get("service") or ""
        user = info.get("user") or ""
        post_id = info.get("post_id") or ""
        filter_type = info.get("filter_type") or ""
        is_single = info.get("is_single_post", False)

        client_kwargs = {
            "headers": self.HEADERS,
            "timeout": 20.0,
            "follow_redirects": True,
        }

        async with httpx.AsyncClient(**client_kwargs) as client:
            creator_name = user
            if service and user:
                try:
                    prof_resp = await client.get(f"https://cum.st/api/v1/{service}/user/{user}/profile")
                    if prof_resp.status_code == 200:
                        prof_data = prof_resp.json()
                        creator_name = prof_data.get("displayName") or prof_data.get("name") or user
                except Exception as e:
                    LOGGER.debug(f"cum.st profile fetch error: {e}")

            if is_single:
                try:
                    api_url = f"https://cum.st/api/v1/{service}/user/{user}/post/{post_id}" if service and user else f"https://cum.st/api/v1/post/{post_id}"
                    resp = await client.get(api_url)
                    if resp.status_code == 200:
                        post = resp.json()
                        title = post.get("title") or f"Post {post_id}"
                        folder = f"[OnlyHaven] {sanitize_filename(creator_name)} - {sanitize_filename(title[:40])}"
                        if media_filter != "all":
                            folder += f" ({media_filter.capitalize()})"
                        items = self._parse_cum_media(post, media_filter)
                        return {
                            "creator": creator_name,
                            "title": title,
                            "folder": folder,
                            "items": items,
                            "count": len(items),
                        }
                except Exception as e:
                    LOGGER.debug(f"cum.st single post error: {e}")
            else:
                effective_api_type = ""
                if media_filter == "videos":
                    effective_api_type = "videos"
                elif media_filter == "images":
                    effective_api_type = "photos"
                elif filter_type:
                    effective_api_type = filter_type

                filter_param = f"&type={effective_api_type}" if effective_api_type else ""

                # Fetch page 0 first to determine total posts
                first_url = f"https://cum.st/api/v1/{service}/user/{user}/posts?o=0{filter_param}"
                first_resp = await client.get(first_url)
                if first_resp.status_code != 200:
                    return {"creator": creator_name, "folder": f"[OnlyHaven] {creator_name}", "items": [], "count": 0}
                first_data = first_resp.json()
                total = first_data.get("total", 0) if isinstance(first_data, dict) else 0
                all_posts = list(first_data.get("posts", [])) if isinstance(first_data, dict) else (list(first_data) if isinstance(first_data, list) else [])

                need_more = (max_posts <= 0 or max_posts > len(all_posts)) and len(all_posts) >= 50
                if need_more:
                    if total > 50:
                        total_target = min(total, max_posts) if max_posts > 0 else total
                        offsets = list(range(50, total_target, 50))
                        sem = asyncio.Semaphore(6)

                        async def fetch_cum_off(off):
                            for retry in range(3):
                                try:
                                    async with sem:
                                        r = await client.get(
                                            f"https://cum.st/api/v1/{service}/user/{user}/posts?o={off}{filter_param}",
                                            timeout=20.0
                                        )
                                        if r.status_code == 200:
                                            d = r.json()
                                            return d.get("posts", []) if isinstance(d, dict) else (d if isinstance(d, list) else [])
                                except Exception:
                                    await asyncio.sleep(0.4 * (retry + 1))
                            return []

                        batches = await asyncio.gather(*[fetch_cum_off(off) for off in offsets])
                        for b in batches:
                            if b:
                                all_posts.extend(b)
                    else:
                        # Fallback window loop
                        curr_off = 50
                        sem = asyncio.Semaphore(6)
                        while True:
                            win_offs = [curr_off + (i * 50) for i in range(5)]
                            if max_posts > 0:
                                win_offs = [o for o in win_offs if o < max_posts]
                                if not win_offs:
                                    break

                            async def fetch_cum_win(off):
                                try:
                                    async with sem:
                                        r = await client.get(
                                            f"https://cum.st/api/v1/{service}/user/{user}/posts?o={off}{filter_param}",
                                            timeout=20.0
                                        )
                                        if r.status_code == 200:
                                            d = r.json()
                                            b = d.get("posts", []) if isinstance(d, dict) else (d if isinstance(d, list) else [])
                                            return (off, b)
                                except Exception:
                                    pass
                                return (off, [])

                            res = await asyncio.gather(*[fetch_cum_win(o) for o in win_offs])
                            res.sort(key=lambda x: x[0])
                            stop_win = False
                            for off, b in res:
                                if not b:
                                    stop_win = True
                                    break
                                all_posts.extend(b)
                                if len(b) < 50:
                                    stop_win = True
                                    break
                                if max_posts > 0 and len(all_posts) >= max_posts:
                                    stop_win = True
                                    break
                            if stop_win:
                                break
                            curr_off += 250

                if max_posts > 0 and len(all_posts) > max_posts:
                    all_posts = all_posts[:max_posts]

                folder = f"[OnlyHaven] {sanitize_filename(creator_name)}"
                if media_filter != "all":
                    folder += f" ({media_filter.capitalize()})"
                elif filter_type:
                    folder += f" ({filter_type.capitalize()})"

                all_items = []
                seen_urls = set()
                for p in all_posts:
                    for item in self._parse_cum_media(p, media_filter):
                        if item["url"] not in seen_urls:
                            seen_urls.add(item["url"])
                            all_items.append(item)

                return {
                    "creator": creator_name,
                    "title": f"{creator_name} Profile",
                    "folder": folder,
                    "items": all_items,
                    "count": len(all_items),
                }

        return {"creator": user or "Unknown", "folder": f"[OnlyHaven] {user}", "items": [], "count": 0}

    def _parse_cum_media(self, post: dict, media_filter: str = "all") -> list:
        items = []
        post_id = str(post.get("id") or "")
        published_val = post.get("published") or ""
        if isinstance(published_val, (int, float)):
            try:
                published = time.strftime("%Y-%m-%d", time.gmtime(published_val))
            except Exception:
                published = str(published_val)
        else:
            published = str(published_val).split("T")[0]
        attachments = post.get("attachments") or []

        for att in attachments:
            if not isinstance(att, dict):
                continue
            sha = att.get("sha256")
            if not sha:
                continue
            kind = att.get("kind") or ""
            filename = att.get("originalFilename") or f"{sha}.jpg"
            ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ("mp4" if kind == "video" else "jpg")
            dotted_ext = f".{ext}"

            if media_filter == "videos" and kind != "video" and dotted_ext not in VIDEO_EXTS:
                continue
            elif media_filter == "images" and kind != "image" and dotted_ext not in IMAGE_EXTS:
                continue

            url = f"https://e2.cum.st/media/{sha}/original.{ext}"
            items.append({
                "url": url,
                "filename": sanitize_filename(filename),
                "post_id": post_id,
                "published": published,
            })
        return items

    async def _extract_erome(self, url: str, info: dict, media_filter: str = "all") -> dict:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        }
        async with httpx.AsyncClient(headers=headers, timeout=20.0, follow_redirects=True) as client:
            try:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return {"creator": "Erome", "folder": "Erome", "items": [], "count": 0}

                html_text = resp.text
                items = []

                # Find videos
                if media_filter in ("all", "videos"):
                    vid_sources = re.findall(r'<source\s+[^>]*src=["\']([^"\']+)["\']', html_text, re.IGNORECASE)
                    for v_url in vid_sources:
                        fname = ospath.basename(urlparse(v_url).path) or f"video_{token_urlsafe(4)}.mp4"
                        items.append({"url": v_url, "filename": sanitize_filename(fname)})

                # Find images
                if media_filter in ("all", "images"):
                    img_sources = re.findall(r'<img\s+[^>]*class=["\'][^"\']*img-front[^"\']*["\'][^>]*data-src=["\']([^"\']+)["\']', html_text, re.IGNORECASE)
                    if not img_sources:
                        img_sources = re.findall(r'<img\s+[^>]*class=["\'][^"\']*img-front[^"\']*["\'][^>]*src=["\']([^"\']+)["\']', html_text, re.IGNORECASE)

                    for i_url in img_sources:
                        fname = ospath.basename(urlparse(i_url).path) or f"image_{token_urlsafe(4)}.jpg"
                        items.append({"url": i_url, "filename": sanitize_filename(fname)})

                title_match = re.search(r'<h1>(.*?)</h1>', html_text, re.DOTALL)
                title = sanitize_filename(title_match.group(1).strip()) if title_match else (info.get("album_id") or "Erome Album")
                folder = f"[Erome] {title}"
                if media_filter != "all":
                    folder += f" ({media_filter.capitalize()})"

                return {
                    "creator": "Erome",
                    "title": title,
                    "folder": folder,
                    "items": items,
                    "count": len(items),
                }
            except Exception as e:
                LOGGER.error(f"Erome extraction error: {e}")
                return {"creator": "Erome", "folder": "Erome", "items": [], "count": 0}

    async def _extract_hotleak(self, url: str, info: dict, max_posts: int, media_filter: str = "all") -> dict:
        user = info.get("user") or ""
        post_id = info.get("post_id") or ""
        is_single = info.get("is_single_post", False)
        filter_type = info.get("filter_type") or ""

        headers = {
            "User-Agent": self.HEADERS["User-Agent"],
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"https://hotleak.vip/{user}",
        }

        async with httpx.AsyncClient(headers=headers, timeout=25.0, follow_redirects=True) as client:
            creator_name = user
            if is_single:
                try:
                    r = await client.get(url, headers={"User-Agent": headers["User-Agent"]})
                    if r.status_code == 200:
                        html_text = r.text
                        title_m = re.search(r'<title>(.*?)</title>', html_text)
                        title = title_m.group(1).split("OnlyFans")[0].strip() if title_m else f"Hotleak {post_id}"
                        dvs = re.findall(r'data-video=[\"\']([^\"\']+)[\"\']', html_text)
                        items = []
                        if dvs:
                            raw_dv = unescape(dvs[0])
                            data = json.loads(raw_dv)
                            src = data['source'][0]['src']
                            m3u8_url = base64.b64decode(src[16:-16][::-1]).decode('utf-8', errors='ignore')
                            items.append({
                                "url": m3u8_url,
                                "filename": sanitize_filename(f"{post_id}.mp4"),
                                "post_id": post_id,
                                "is_hls": True,
                            })
                        else:
                            img_m = re.findall(r'https?://image-cdn\.hotleak\.vip/storage/images/[^\s\"\']+\.webp', html_text)
                            if img_m:
                                full_img = [img for img in img_m if not img.endswith("_thumb.webp")]
                                img_url = full_img[0] if full_img else img_m[0]
                                items.append({
                                    "url": img_url,
                                    "filename": sanitize_filename(f"{post_id}.webp"),
                                    "post_id": post_id,
                                    "is_hls": False,
                                })

                        return {
                            "creator": user,
                            "title": title,
                            "folder": f"[Hotleak] {sanitize_filename(user)} - {sanitize_filename(post_id)}",
                            "items": items,
                            "count": len(items),
                        }
                except Exception as e:
                    LOGGER.debug(f"hotleak single extract error: {e}")
                    return {"creator": user, "folder": f"[Hotleak] {user}", "items": [], "count": 0}
            else:
                try:
                    prof_r = await client.get(f"https://hotleak.vip/{user}", headers={"User-Agent": headers["User-Agent"]})
                    if prof_r.status_code == 200:
                        title_m = re.search(r'<title>(.*?)(?:aka|OnlyFans|leaked)', prof_r.text, re.IGNORECASE)
                        if title_m:
                            creator_name = title_m.group(1).strip()
                except Exception as e:
                    LOGGER.debug(f"hotleak creator name error: {e}")

                effective_api_type = "all"
                if media_filter == "videos":
                    effective_api_type = "videos"
                elif media_filter == "images":
                    effective_api_type = "photos"
                elif filter_type == "videos":
                    effective_api_type = "videos"
                elif filter_type == "images":
                    effective_api_type = "photos"

                all_raw_items = []
                sem = asyncio.Semaphore(5)

                p1_url = f"https://hotleak.vip/{user}?page=1&type={effective_api_type}&order=desc"
                p1_resp = await client.get(p1_url)
                if p1_resp.status_code != 200:
                    return {"creator": creator_name, "folder": f"[Hotleak] {creator_name}", "items": [], "count": 0}

                try:
                    p1_data = p1_resp.json()
                except Exception:
                    p1_data = []

                if isinstance(p1_data, list):
                    all_raw_items.extend(p1_data)

                if len(p1_data) == 48 and (max_posts <= 0 or len(all_raw_items) < max_posts):
                    max_pages = 50 if max_posts <= 0 else ((max_posts + 47) // 48)
                    curr_p = 2
                    while curr_p <= max_pages:
                        batch_pages = list(range(curr_p, min(curr_p + 4, max_pages + 1)))

                        async def fetch_page(p):
                            for retry in range(3):
                                try:
                                    async with sem:
                                        r = await client.get(
                                            f"https://hotleak.vip/{user}?page={p}&type={effective_api_type}&order=desc",
                                            timeout=20.0
                                        )
                                        if r.status_code == 200:
                                            d = r.json()
                                            return d if isinstance(d, list) else []
                                except Exception:
                                    await asyncio.sleep(0.4 * (retry + 1))
                            return []

                        results = await asyncio.gather(*[fetch_page(p) for p in batch_pages])
                        has_empty = False
                        for res in results:
                            if not res:
                                has_empty = True
                                break
                            all_raw_items.extend(res)
                            if len(res) < 48:
                                has_empty = True
                                break
                            if max_posts > 0 and len(all_raw_items) >= max_posts:
                                has_empty = True
                                break

                        if has_empty:
                            break
                        curr_p += len(batch_pages)

                if max_posts > 0 and len(all_raw_items) > max_posts:
                    all_raw_items = all_raw_items[:max_posts]

                items = []
                seen_ids = set()
                for it in all_raw_items:
                    if not isinstance(it, dict):
                        continue
                    item_id = str(it.get("id") or "")
                    if not item_id or item_id in seen_ids:
                        continue
                    seen_ids.add(item_id)

                    obf = it.get("stream_url_play") or ""
                    banner = it.get("banner") or it.get("image") or ""
                    is_vid = it.get("type") == 1 or bool(obf)

                    if is_vid:
                        if media_filter == "images":
                            continue
                        if obf:
                            try:
                                m3u8_url = base64.b64decode(obf[16:-16][::-1]).decode('utf-8', errors='ignore')
                                items.append({
                                    "url": m3u8_url,
                                    "filename": sanitize_filename(f"{creator_name}_{item_id}.mp4"),
                                    "post_id": item_id,
                                    "is_hls": True,
                                })
                            except Exception:
                                pass
                    else:
                        if media_filter == "videos":
                            continue
                        if banner:
                            img_url = f"https://image-cdn.hotleak.vip/{banner}" if not banner.startswith("http") else banner
                            ext = banner.rsplit(".", 1)[-1].lower() if "." in banner else "webp"
                            items.append({
                                "url": img_url,
                                "filename": sanitize_filename(f"{creator_name}_{item_id}.{ext}"),
                                "post_id": item_id,
                                "is_hls": False,
                            })

                folder = f"[Hotleak] {sanitize_filename(creator_name)}"
                if media_filter != "all":
                    folder += f" ({media_filter.capitalize()})"
                elif filter_type:
                    folder += f" ({filter_type.capitalize()})"

                return {
                    "creator": creator_name,
                    "title": f"{creator_name} Profile",
                    "folder": folder,
                    "items": items,
                    "count": len(items),
                }


class GalleryDLLogHandler(Handler):
    def __init__(self):
        super().__init__(level=ERROR)
        self.errors = []

    def emit(self, record):
        self.errors.append(record.getMessage())


class GalleryDLOutput(NullOutput):
    def __init__(self, obj):
        self._obj = obj

    def start(self, path):
        self._obj._current_file = path

    def skip(self):
        self._obj._skipped_count += 1

    def success(self, path):
        if ospath.exists(path):
            fsize = ospath.getsize(path)
            self._obj._downloaded_bytes += fsize
        self._obj._completed_count += 1
        self._obj._current_file = ""


class CoomDLHelper:
    def __init__(self, listener):
        self._downloaded_bytes = 0
        self._download_speed = 0
        self._listener = listener
        self._gid = ""
        self._completed_count = 0
        self._skipped_count = 0
        self._total_items = 0
        self._current_file = ""
        self._last_check_time = 0
        self._last_check_bytes = 0
        self._user_set_name = False
        self._user_opts = {}
        self._size = 0
        self._task_id = ""
        self._last_download_error = ""
        self._rate_limit_until = 0.0
        self._cancel_event = asyncio.Event()

    @property
    def retry_in(self):
        return max(0, ceil(self._rate_limit_until - time.monotonic()))

    async def _wait_for_rate_limit(self, delay):
        self._rate_limit_until = time.monotonic() + delay
        try:
            await self._wait_or_cancel(delay)
        finally:
            self._rate_limit_until = 0.0

    async def _wait_or_cancel(self, delay):
        if delay <= 0 or self._listener.is_cancelled:
            return
        try:
            await asyncio.wait_for(self._cancel_event.wait(), timeout=delay)
        except TimeoutError:
            pass

    @property
    def download_speed(self):
        now = time.time()
        elapsed = now - self._last_check_time
        if elapsed >= 0.5:
            current = self._downloaded_bytes
            self._download_speed = max(0, current - self._last_check_bytes) / elapsed
            self._last_check_time = now
            self._last_check_bytes = current
        return self._download_speed

    @property
    def downloaded_bytes(self):
        return self._downloaded_bytes

    @property
    def upload_speed(self):
        if hasattr(self, "_uploader") and self._uploader:
            try:
                return self._uploader.speed
            except Exception:
                return 0
        return 0

    @property
    def size(self):
        return self._size or self._listener.size

    @property
    def progress(self):
        total_sz = self.size
        if total_sz > 0:
            return min(100.0, (self.downloaded_bytes / total_sz) * 100)
        elif self._total_items > 0:
            return min(100.0, (self._completed_count / self._total_items) * 100)
        return 0

    def _scan_size(self, path: str) -> int:
        total = 0
        if ospath.isdir(path):
            for dirpath, _, filenames in walk(path):
                for f in filenames:
                    fp = ospath.join(dirpath, f)
                    if ospath.exists(fp):
                        total += ospath.getsize(fp)
        return total

    async def _release_queue_slots(self):
        try:
            from .... import non_queued_dl, non_queued_up, queue_dict_lock
            from ...ext_utils.task_manager import start_from_queued
            async with queue_dict_lock:
                if self._listener.mid in non_queued_dl:
                    non_queued_dl.remove(self._listener.mid)
                if self._listener.mid in non_queued_up:
                    non_queued_up.remove(self._listener.mid)
            await start_from_queued()
        except Exception as e:
            LOGGER.debug(f"Queue release error: {e}")

    async def _on_download_error(self, error: str):
        self._listener.is_cancelled = True
        if self._task_id:
            try:
                await CoomTaskManager.update_task_status(self._task_id, "interrupted")
            except Exception:
                pass
        await self._release_queue_slots()
        await self._listener.on_download_error(error)

    async def _on_download_start(self, from_queue: bool = False):
        async with task_dict_lock:
            task_dict[self._listener.mid] = CoomDLStatus(
                self._listener, self, self._gid
            )
        if not from_queue:
            await self._listener.on_download_start()
            if self._listener.multi <= 1 and not self._listener.is_rss:
                await send_status_message(self._listener.message)

    async def add_download(self, path: str, options: dict = None):
        task_id = generate_task_id(
            self._listener.link,
            getattr(self._listener, "media_filter", "all"),
            getattr(self._listener, "user_id", 0),
        )
        if task_id in ACTIVE_COOM_TASKS:
            await self._listener.on_download_error("This CoomDL batch is already running or queued.")
            return
        ACTIVE_COOM_TASKS.add(task_id)
        try:
            await self._queue_download(path, options)
        finally:
            ACTIVE_COOM_TASKS.discard(task_id)

    async def _queue_download(self, path: str, options: dict | None):
        self._gid = token_urlsafe(10)
        self._user_opts = options or {}
        self._user_set_name = bool(self._listener.name)

        await self._on_download_start()

        if not self._listener.name:
            self._listener.name = "coom-dl"

        msg, button = await stop_duplicate_check(self._listener)
        if msg:
            await self._listener.on_download_error(msg, button)
            return

        add_to_queue, event = await check_running_tasks(self._listener, check_space=not staging_root())
        if add_to_queue:
            LOGGER.info(f"Added to Queue/Download: {self._listener.name}")
            async with task_dict_lock:
                task_dict[self._listener.mid] = QueueStatus(
                    self._listener, self._gid, "dl"
                )
            await event.wait()
            if self._listener.is_cancelled:
                return
            LOGGER.info(f"Start Queued Download from coom-dl: {self._listener.name}")
            await self._on_download_start(True)

        if not add_to_queue:
            LOGGER.info(f"Starting Download with coom-dl: {self._listener.name}")

        await self._download(path)

    async def _download(self, path: str):
        try:
            self._last_check_time = time.time()
            self._last_check_bytes = 0

            extractor = CoomDLExtractor()
            max_limit = 0
            if hasattr(self._listener, "multi") and self._listener.multi > 0:
                max_limit = self._listener.multi

            media_filter = getattr(self._listener, "media_filter", "all")
            user_id = getattr(self._listener, "user_id", 0)
            self._task_id = generate_task_id(self._listener.link, media_filter, user_id)

            try:
                extracted = await extractor.extract(
                    self._listener.link, max_posts=max_limit, media_filter=media_filter
                )
            except Exception:
                if not DownloadJob:
                    raise
                LOGGER.warning("Native media extraction failed; trying gallery-dl", exc_info=True)
                extracted = {}
            if self._listener.is_cancelled:
                await self._release_queue_slots()
                return
            items = extracted.get("items", [])

            if staging_root() or getattr(self._listener, "use_temporary_storage", False) is True:
                # Native results may omit byte counts. Use the video count to
                # decide where to stage the batch without probing every URL.
                video_count = sum(
                    item.get("is_hls") is True or ospath.splitext(item.get("filename", ""))[1].lower() in VIDEO_EXTS
                    for item in items
                )
                estimated_size = video_count * 32 * 1024 ** 2
                working_size = min(estimated_size, GIB) if self._listener.is_leech is True else estimated_size
                path = reserve_staging(self._listener, path, size=estimated_size, working_size=working_size)
                await check_download_space(self._listener)

            if items:
                LOGGER.info(f"CoomDL API extracted {len(items)} items for {extracted.get('creator')} (filter: {media_filter})")
                if not self._user_set_name:
                    self._listener.name = extracted["folder"]

                target_dir = ospath.join(path, self._listener.name)
                os.makedirs(target_dir, exist_ok=True)

                # Check if previous interrupted task exists and migrate files
                prev_task = await CoomTaskManager.get_task(self._task_id)
                if not prev_task:
                    candidate = await CoomTaskManager.find_task_by_url(self._listener.link, media_filter, user_id)
                    if candidate and candidate.get("status") in ("interrupted", "failed"):
                        prev_task = candidate

                reset_cp = getattr(self._listener, "reset_checkpoint", False)
                is_leech = getattr(self._listener, "is_leech", False)
                up_dest = getattr(self._listener, "up_dest", "")
                reuse_checkpoint = (
                    prev_task
                    and not reset_cp
                    and prev_task.get("is_leech", False) == is_leech
                    and prev_task.get("up_dest", "") == up_dest
                )
                if reuse_checkpoint:
                    prev_target = prev_task.get("target_dir")
                    if prev_target and ospath.isdir(prev_target) and prev_target != target_dir:
                        LOGGER.info(f"Migrating files from previous directory {prev_target} -> {target_dir}")
                        for fname in os.listdir(prev_target):
                            src_p = ospath.join(prev_target, fname)
                            dst_p = ospath.join(target_dir, fname)
                            if ospath.isfile(src_p) and not ospath.exists(dst_p) and not fname.endswith(".part"):
                                try:
                                    shmove(src_p, dst_p)
                                except Exception as me:
                                    LOGGER.debug(f"File migration failed: {me}")

                comp_files = prev_task.get("completed_filenames", []) if reuse_checkpoint else []

                # Save task state before downloading
                await CoomTaskManager.save_task({
                    "task_id": self._task_id,
                    "url": self._listener.link,
                    "media_filter": media_filter,
                    "user_id": user_id,
                    "is_leech": is_leech,
                    "up_dest": up_dest,
                    "title": extracted.get("title", ""),
                    "creator": extracted.get("creator", ""),
                    "folder": self._listener.name,
                    "target_dir": target_dir,
                    "total_items": len(items),
                    "use_temporary_storage": getattr(self._listener, "use_temporary_storage", False) is True,
                    "completed_filenames": comp_files,
                    "media_cooldowns": {
                        host: deadline
                        for host, deadline in ((prev_task or {}).get("media_cooldowns") or {}).items()
                        if deadline > time.time()
                    },
                    "status": "downloading",
                })

                await self._download_direct_items(items, target_dir, self._task_id)
                if not self._listener.is_cancelled and self._completed_count < len(items):
                    detail = self._last_download_error or "Check the source link and try again."
                    raise RuntimeError(
                        f"Completed {self._completed_count}/{len(items)} files. "
                        f"{detail} Use /coomresume to continue from the checkpoint."
                    )
            else:
                LOGGER.info("Direct CoomDL extraction had no items; attempting gallery-dl fallback...")
                await sync_to_async(self._download_via_gallery_dl, path)
                if media_filter in ("videos", "images"):
                    self._prune_by_filter(path, media_filter)

            if getattr(self, "_leech_uploaded", False):
                if self._task_id:
                    await CoomTaskManager.update_task_status(self._task_id, "completed")
                await self._release_queue_slots()
                return

            if self._listener.is_cancelled:
                if self._task_id:
                    await CoomTaskManager.update_task_status(self._task_id, "interrupted")
                await self._release_queue_slots()
                return

            actual_size = self._scan_size(path)
            if actual_size > 0:
                self._downloaded_bytes = actual_size
                self._size = actual_size
                self._listener.size = actual_size

            if not ospath.exists(path) or (
                ospath.isdir(path) and len(listdir(path)) == 0
            ):
                if self._task_id:
                    await CoomTaskManager.update_task_status(self._task_id, "failed")
                await self._on_download_error(
                    "No files downloaded. Please check if the link is active and valid."
                )
                return

            if not self._user_set_name:
                self._set_name(path)

            if self._task_id:
                await CoomTaskManager.update_task_status(self._task_id, "completed")
            await self._listener.on_download_complete()

        except Exception as e:
            if not self._listener.is_cancelled:
                LOGGER.error(f"CoomDL execution error: {e}")
                await self._on_download_error(str(e))

    async def _download_hls(self, url, part_file):
        process = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-nostdin", "-nostats", "-xerror",
            "-loglevel", "repeat+level+trace",
            "-rw_timeout", "30000000",
            "-http_persistent", "1", "-http_multiple", "0",
            "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
            "-headers", f"Referer: https://hotleak.vip/\r\nUser-Agent: {CoomDLExtractor.HEADERS['User-Agent']}\r\n",
            "-i", url, "-c", "copy", "-bsf:a", "aac_adtstoasc",
            "-movflags", "+faststart", "-f", "mp4", part_file,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        diagnostics = asyncio.create_task(self._read_hls_diagnostics(process.stderr))
        last_size = 0
        last_progress = time.monotonic()
        try:
            while not diagnostics.done():
                await asyncio.wait({diagnostics}, timeout=1)
                if self._listener.is_cancelled:
                    return
                check_staging_space(getattr(self._listener, "dir", None))
                size = ospath.getsize(part_file) if ospath.exists(part_file) else 0
                if size > last_size:
                    self._downloaded_bytes += size - last_size
                    last_size = size
                    last_progress = time.monotonic()
                elif time.monotonic() - last_progress > 120:
                    raise RuntimeError("FFmpeg made no download progress for 120 seconds.")

            detail = diagnostics.result()
            if await process.wait():
                raise RuntimeError(f"FFmpeg exited {process.returncode}. {detail}")
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            diagnostics.cancel()
            await asyncio.gather(diagnostics, return_exceptions=True)
            await process.communicate()

    @staticmethod
    async def _read_hls_diagnostics(stderr):
        # FFmpeg reports response headers at trace level. Consume them without
        # logging them so cookies and signed URLs stay out of bot output.
        limited_context = None
        limited = False
        retry_after = None
        detail = ""
        async for line in stderr:
            header = HLS_HEADER.match(line)
            if header:
                context, value = header.groups()
                if HLS_429_STATUS.match(value):
                    limited = True
                    limited_context = context
                elif limited_context == context:
                    if not value:
                        raise MediaRateLimitError(retry_after)
                    if value.lower().startswith(b"retry-after:"):
                        retry_after = value.split(b":", 1)[1].strip().decode("ascii", "replace")
                continue
            if b"[warning]" in line or b"[error]" in line:
                if HLS_RATE_LIMIT.search(line):
                    limited = True
                elif not limited and HLS_SEGMENT_FAILURE.search(line):
                    raise RuntimeError("FFmpeg could not read a required HLS segment.")
                detail = MEDIA_URL.sub("[media URL]", line.decode("utf-8", "replace")).strip()[:300]
        if limited:
            raise MediaRateLimitError(retry_after)
        return detail

    async def _download_file(self, client, item, dest_file, task_id, cooldowns):
        url = item["url"]
        parsed_url = urlparse(url)
        is_hls = item.get("is_hls", False) or parsed_url.path.lower().endswith(".m3u8")
        if is_hls and not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg is required to download HLS videos.")

        part_file = f"{dest_file}.part"
        hostname = parsed_url.hostname or ""
        host = MEDIA_HOSTS[hostname]
        saved_delay = cooldowns.get(hostname, 0) - time.time()
        if saved_delay > 0 and cooldowns[hostname] > host.retry_at:
            host.retry_at = cooldowns[hostname]
            host.slow_until = time.monotonic() + saved_delay + 600
        rate_limits = 0
        cooldown_used = 0
        failures = 0
        while not self._listener.is_cancelled:
            async with host.lock:
                delay = max(0, ceil(host.retry_at - time.time()))
                if not delay:
                    await self._wait_or_cancel(max(0, host.next_start - time.monotonic()))
                    if self._listener.is_cancelled:
                        return False
                    attempt_bytes = self._downloaded_bytes
                    published = False
                    try:
                        check_staging_space(getattr(self._listener, "dir", None))
                        if is_hls:
                            await self._download_hls(url, part_file)
                        else:
                            async with client.stream("GET", url) as resp:
                                if resp.status_code == 429 or (
                                    resp.status_code == 503 and "Retry-After" in resp.headers
                                ):
                                    raise MediaRateLimitError(
                                        resp.headers.get("Retry-After"), status=resp.status_code
                                    )
                                if resp.status_code != 200:
                                    resp.raise_for_status()
                                    raise RuntimeError(f"Unexpected HTTP {resp.status_code} for full media.")
                                with open(part_file, "wb", buffering=1048576) as output:
                                    async for chunk in resp.aiter_bytes(chunk_size=1048576):
                                        if self._listener.is_cancelled:
                                            return False
                                        check_staging_space(getattr(self._listener, "dir", None))
                                        output.write(chunk)
                                        self._downloaded_bytes += len(chunk)

                        if self._listener.is_cancelled:
                            return False
                        size = ospath.getsize(part_file) if ospath.exists(part_file) else 0
                        if not size:
                            raise RuntimeError("The media server returned an empty file.")
                        os.replace(part_file, dest_file)
                        self._downloaded_bytes = attempt_bytes + size
                        published = True
                        return True
                    except MediaRateLimitError as error:
                        fallback = RATE_LIMIT_COOLDOWN * 2 ** rate_limits
                        rate_limits += 1
                        delay = error.delay if error.delay is not None else fallback
                        host.retry_at = time.time() + delay
                        host.slow_until = time.monotonic() + delay + 600
                        cooldowns[hostname] = host.retry_at
                        if task_id:
                            await CoomTaskManager.update_task(task_id, {"media_cooldowns": cooldowns.copy()})
                        if rate_limits > MAX_RATE_LIMIT_RETRIES or cooldown_used + delay > MAX_AUTOMATIC_COOLDOWN:
                            raise MediaRateLimitError(delay, status=error.status) from None
                        LOGGER.warning(
                            "CoomDL media returned HTTP %s. Retrying the same file after a %ss cooldown (%s/%s).",
                            error.status, delay, rate_limits, MAX_RATE_LIMIT_RETRIES,
                        )
                    except StagingError:
                        raise
                    except (httpx.HTTPError, OSError, RuntimeError) as error:
                        if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS):
                            raise
                        failures += 1
                        retryable = not isinstance(error, httpx.HTTPStatusError) or error.response.status_code in (
                            408, 425, 500, 502, 503, 504,
                        )
                        if failures >= 3 or not retryable:
                            self._last_download_error = MEDIA_URL.sub("[media URL]", str(error))
                            return False
                    finally:
                        now = time.monotonic()
                        interval = MEDIA_SLOW_INTERVAL if now < host.slow_until else MEDIA_START_INTERVAL
                        host.next_start = now + interval
                        if not published:
                            self._downloaded_bytes = attempt_bytes
                            try:
                                os.unlink(part_file)
                            except FileNotFoundError:
                                pass

            if delay:
                if cooldown_used + delay > MAX_AUTOMATIC_COOLDOWN:
                    raise MediaRateLimitError(delay)
                cooldown_used += delay
                await self._wait_for_rate_limit(delay)
            else:
                await self._wait_or_cancel(2 ** failures)
        return False

    async def _download_direct_items(self, items: list, target_dir: str, task_id: str = ""):
        self._total_items = len(items)
        is_leech = getattr(self._listener, "is_leech", False) is True
        reset_cp = getattr(self._listener, "reset_checkpoint", False)

        uploader = None
        if is_leech:
            from ..upload_utils.telegram_uploader import TelegramUploader
            uploader = TelegramUploader(self._listener, target_dir)
            self._uploader = uploader

        task_info = (await CoomTaskManager.get_task(task_id) or {}) if task_id else {}
        completed_set = set() if reset_cp else set(task_info.get("completed_filenames", []))
        cooldowns = dict(task_info.get("media_cooldowns") or {})
        existing_files = {}
        if not reset_cp:
            for filename in listdir(target_dir):
                prefix, _, base_name = filename.partition("_")
                file_path = ospath.join(target_dir, filename)
                if prefix.isdecimal() and not filename.endswith(".part") and ospath.isfile(file_path):
                    if ospath.getsize(file_path) > 0:
                        existing_files[base_name] = file_path

        client_kwargs = {
            "timeout": httpx.Timeout(45.0, connect=20.0, read=60.0, write=60.0, pool=60.0),
            "follow_redirects": True,
            "headers": {**CoomDLExtractor.HEADERS, "Connection": "keep-alive"},
            "limits": httpx.Limits(max_keepalive_connections=4, max_connections=4, keepalive_expiry=120.0),
        }

        if uploader is not None:
            # Overlapped double-buffering pipeline for Leech tasks:
            # Downloader prefetches next file while current file is uploading to Telegram.
            # disk_slots bounds disk usage so at most 2 files can exist on disk at any instant.
            upload_queue = asyncio.Queue(maxsize=1)
            disk_slots = asyncio.Semaphore(2)
            download_error = None

            async def download_worker(client):
                nonlocal download_error
                for idx, item in enumerate(items, 1):
                    if self._listener.is_cancelled:
                        break

                    base_name = item.get("filename") or f"file_{idx}"
                    existing_file = existing_files.get(base_name)
                    dest_file = existing_file or ospath.join(target_dir, f"{idx:03d}_{base_name}")

                    if base_name in completed_set:
                        LOGGER.info(f"Skipping already completed/uploaded item {idx}/{len(items)}: {base_name}")
                        self._completed_count += 1
                        continue

                    await disk_slots.acquire()
                    if self._listener.is_cancelled:
                        disk_slots.release()
                        break

                    self._current_file = dest_file
                    self._current_action = "download"
                    self._listener.batch_item_index = idx - 1
                    self._listener.batch_total = len(items)

                    try:
                        downloaded = existing_file or await self._download_file(client, item, dest_file, task_id, cooldowns)
                    except (MediaRateLimitError, StagingError) as error:
                        disk_slots.release()
                        download_error = error
                        break
                    if downloaded and ospath.isfile(dest_file):
                        await upload_queue.put((dest_file, base_name, idx))
                    else:
                        disk_slots.release()
                        if not self._listener.is_cancelled:
                            LOGGER.warning(f"Failed to download item {idx}: {base_name}")
                            self._skipped_count += 1
                        self._current_file = ""

                await upload_queue.put(None)

            async def upload_worker():
                while True:
                    q_data = await upload_queue.get()
                    if q_data is None:
                        upload_queue.task_done()
                        break

                    dest_file, base_name, idx = q_data
                    try:
                        if not self._listener.is_cancelled:
                            self._current_action = "upload"
                            up_ok = await uploader.upload_single_file(dest_file)
                            if up_ok:
                                if task_id:
                                    await CoomTaskManager.mark_file_completed(task_id, base_name)
                                self._completed_count += 1
                            else:
                                self._last_download_error = f"Telegram upload failed for item {idx}."
                                self._skipped_count += 1
                                LOGGER.warning(f"Failed to upload item {idx}: {base_name}")
                    finally:
                        disk_slots.release()
                        upload_queue.task_done()

            async with httpx.AsyncClient(**client_kwargs) as client:
                workers = [
                    asyncio.create_task(download_worker(client)),
                    asyncio.create_task(upload_worker()),
                ]
                try:
                    await asyncio.gather(*workers)
                except BaseException:
                    # An HTTP/HLS failure must not leave the upload worker
                    # waiting forever for the next file or sentinel.
                    for worker in workers:
                        worker.cancel()
                    await asyncio.gather(*workers, return_exceptions=True)
                    raise

            if download_error is not None:
                raise download_error

            if self._listener.is_cancelled or self._completed_count < len(items):
                return

            if uploader._total_files > 0:
                await uploader.finish_upload()
                self._leech_uploaded = True
            elif self._completed_count == len(items) and len(items) > 0:
                from ...telegram_helper.message_utils import send_message
                await send_message(
                    self._listener.message,
                    f"✅ <b>All {len(items)} files</b> were already uploaded in a previous session!",
                )
                if task_id:
                    await CoomTaskManager.update_task_status(task_id, "completed")
                await self._release_queue_slots()
                if is_staged(getattr(self._listener, "dir", None)):
                    await clean_download(self._listener.dir)
                await self._listener.clean()
                self._leech_uploaded = True

        else:
            # Mirror mode (no Telegram leech uploader during download phase)
            async with httpx.AsyncClient(**client_kwargs) as client:
                for idx, item in enumerate(items, 1):
                    if self._listener.is_cancelled:
                        break

                    base_name = item.get("filename") or f"file_{idx}"
                    existing_file = existing_files.get(base_name)
                    dest_file = existing_file or ospath.join(target_dir, f"{idx:03d}_{base_name}")

                    if base_name in completed_set and existing_file:
                        LOGGER.info(f"Skipping already completed item {idx}/{len(items)}: {base_name}")
                        self._completed_count += 1
                        continue

                    self._current_action = "download"
                    self._current_file = dest_file
                    self._listener.batch_item_index = idx - 1
                    self._listener.batch_total = len(items)

                    downloaded = existing_file or await self._download_file(client, item, dest_file, task_id, cooldowns)
                    if downloaded and ospath.isfile(dest_file):
                        self._completed_count += 1
                        if task_id:
                            await CoomTaskManager.mark_file_completed(task_id, base_name)
                    else:
                        if not self._listener.is_cancelled:
                            LOGGER.warning(f"Failed to download item {idx}: {base_name}")
                            self._skipped_count += 1
                    self._current_file = ""

    def _download_via_gallery_dl(self, path: str):
        if not gdl_config or not DownloadJob:
            raise RuntimeError("gallery-dl is not installed as fallback.")

        error_handler = GalleryDLLogHandler()
        gdl_logger = getLogger("gallery-dl")
        gdl_logger.addHandler(error_handler)
        try:
            gdl_config.clear()

            if self._user_set_name:
                gdl_config.set((), "base-directory", ospath.join(path, self._listener.name))
                gdl_config.set((), "directory", [])
            else:
                gdl_config.set((), "base-directory", path)

            gdl_config.set(("output",), "mode", "null")
            gdl_config.set(("output",), "skip", False)
            gdl_config.set(("downloader",), "retries", 10)
            gdl_config.set(("downloader", "http"), "timeout", 30)
            gdl_config.set(("downloader",), "part", True)
            gdl_config.set(("extractor",), "retries", 10)
            gdl_config.set(("extractor",), "timeout", 30)

            # Enable downloading original videos and files for coomer and kemono
            gdl_config.set(("extractor", "coomer"), "original", True)
            gdl_config.set(("extractor", "kemono"), "original", True)

            if ospath.exists("cookies.txt"):
                gdl_config.set(("extractor",), "cookies", "cookies.txt")

            if self._listener.is_cancelled:
                return

            job = DownloadJob(self._listener.link)
            job.out = GalleryDLOutput(self)
            status = job.run()

            if status != 0 and self._completed_count == 0:
                if error_handler.errors:
                    err = "\n".join(error_handler.errors)
                else:
                    err = f"gallery-dl failed with status code: {status}"
                raise RuntimeError(err)

        finally:
            gdl_logger.removeHandler(error_handler)

    def _prune_by_filter(self, directory: str, media_filter: str):
        if media_filter not in ("videos", "images") or not ospath.exists(directory):
            return
        allowed_exts = VIDEO_EXTS if media_filter == "videos" else IMAGE_EXTS
        for root, _, files in walk(directory):
            for f in files:
                ext = ospath.splitext(f)[1].lower()
                if ext not in allowed_exts:
                    try:
                        os.remove(ospath.join(root, f))
                    except Exception:
                        pass

    def _set_name(self, path: str):
        if not ospath.isdir(path):
            return

        entries = listdir(path)
        if not entries:
            return

        if len(entries) != 1:
            return

        top_entry = entries[0]
        top_path = ospath.join(path, top_entry)

        if not ospath.isdir(top_path):
            self._listener.name = top_entry
            return

        sub_entries = listdir(top_path)
        if not sub_entries:
            return

        if len(sub_entries) == 1:
            sub_entry = sub_entries[0]
            sub_path = ospath.join(top_path, sub_entry)
            temp_dst = ospath.join(path, f".coom_restructure_{token_urlsafe(6)}")
            shmove(sub_path, temp_dst)
            shrmtree(top_path)
            rename(temp_dst, ospath.join(path, sub_entry))
            self._listener.name = sub_entry
        else:
            self._listener.name = top_entry

    async def cancel_task(self):
        self._listener.is_cancelled = True
        self._cancel_event.set()
        LOGGER.info(f"Cancelling CoomDL task: {self._listener.name}")
        if self._task_id:
            try:
                await CoomTaskManager.update_task_status(self._task_id, "interrupted")
            except Exception:
                pass
        await self._listener.on_download_error("Stopped by User!")
