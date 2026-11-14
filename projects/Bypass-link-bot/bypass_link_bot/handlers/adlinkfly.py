"""Handler for AdLinkFly script clones (Droplink, GPLinks, Shrinkme, etc.)."""

import re
import json
from typing import Optional, List
from urllib.parse import urlparse, urljoin
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


class AdLinkFlyHandler(BaseHandler):
    name: str = "AdLinkFly"
    priority: int = 70
    supported_domains: List[str] = [
        "droplink.co", "gplinks.co", "gplinks.com",
        "shrinkme.io", "shareus.io", "cut-urls.com",
        "exe.io", "za.gl", "clicksfly.com", "vnshortener.com",
        "linkx.cc", "adlinkfly.com", "urlpay.in", "flylinks.net",
        "clk.sh", "shorten.sh", "megaurl.in", "revly.click",
        "adbull.me", "cuty.io", "linkrex.net", "shortzon.com",
        "linksly.co", "vurl.com", "shrinkurl.org", "aylink.co",
        "tei.mk", "short-jumbo.com", "oko.sh", "cutdl.xyz"
    ]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": "https://google.com/",
        }
        res = await client.get(url, headers=headers, follow_redirects=True)
        html = res.text

        # 1. Check if redirected to final URL already
        if not self.can_handle(str(res.url)):
            return str(res.url)

        soup = BeautifulSoup(html, "html.parser")

        # Step 1: Handle landing / before-captcha intermediate forms if present
        landing_form = soup.find("form", id="landing") or soup.find("form", id="before-captcha")
        go_form = soup.find("form", id="go-link") or soup.find("form", action=re.compile(r"/links/go"))
        if landing_form and not go_form:
            action = landing_form.get("action", "")
            post_url = urljoin(str(res.url), action) if action else str(res.url)
            data = {inp.get("name"): inp.get("value", "") for inp in landing_form.find_all("input") if inp.get("name")}
            try:
                res2 = await client.post(post_url, data=data, headers={"Referer": str(res.url)}, follow_redirects=True)
                if res2.status_code == 200:
                    html = res2.text
                    soup = BeautifulSoup(html, "html.parser")
                    go_form = soup.find("form", id="go-link") or soup.find("form", action=re.compile(r"/links/go"))
            except Exception:
                pass

        # 2. Look for AdLinkFly form (go-link)
        if go_form:
            action = go_form.get("action", "/links/go")
            post_url = urljoin(str(res.url), action)
            data = {}
            for inp in go_form.find_all("input"):
                name = inp.get("name")
                val = inp.get("value", "")
                if name:
                    data[name] = val
            
            post_headers = {
                "User-Agent": headers["User-Agent"],
                "Referer": str(res.url),
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json, text/javascript, */*; q=0.01",
            }
            try:
                post_res = await client.post(post_url, data=data, headers=post_headers)
                if post_res.status_code == 200:
                    try:
                        res_json = post_res.json()
                        target = res_json.get("url") or res_json.get("message")
                        if target and target.startswith("http"):
                            return target
                    except Exception:
                        pass
                elif post_res.is_redirect:
                    loc = post_res.headers.get("Location")
                    if loc:
                        return urljoin(str(res.url), loc)
            except Exception:
                pass

        # 3. Look for app_vars or direct JS destination
        match_target = re.search(r'var\s+targetUrl\s*=\s*[\'"](https?://[^\'"]+)[\'"]', html)
        if match_target:
            return match_target.group(1)

        match_dest = re.search(r'destination\s*=\s*[\'"](https?://[^\'"]+)[\'"]', html)
        if match_dest:
            return match_dest.group(1)

        # 4. Fallback to bypass API for Cloudflare-heavy sites (e.g. gplinks)
        try:
            resolver = f"https://bypass.city/api/bypass?url={url}"
            api_res = await client.get(resolver, timeout=8.0)
            if api_res.status_code == 200:
                data = api_res.json()
                dest = data.get("destination") or data.get("url")
                if dest and dest.startswith("http"):
                    return dest
        except Exception:
            pass

        return None
