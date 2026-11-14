"""Handler for Ouo.io and Ouo.press."""

import re
from typing import Optional, List
from urllib.parse import urlparse, urljoin
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


class OuoHandler(BaseHandler):
    name: str = "Ouo"
    priority: int = 80
    supported_domains: List[str] = ["ouo.io", "ouo.press"]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        # Step 1: GET initial page
        res = await client.get(url, follow_redirects=True)
        soup = BeautifulSoup(res.text, "html.parser")

        form = soup.find("form")
        if not form:
            # Check if already redirected to final destination
            if not self.can_handle(str(res.url)):
                return str(res.url)
            return None

        action = form.get("action", "")
        post_url = urljoin(str(res.url), action) if action else str(res.url)

        data = {}
        for inp in form.find_all("input"):
            name = inp.get("name")
            val = inp.get("value", "")
            if name:
                data[name] = val

        # Submit Step 1
        headers = {
            "Referer": str(res.url),
            "Content-Type": "application/x-www-form-urlencoded",
        }
        res2 = await client.post(post_url, data=data, headers=headers, follow_redirects=False)

        # Check redirect
        if res2.is_redirect:
            loc = res2.headers.get("Location")
            if loc:
                next_url = urljoin(str(res.url), loc)
                if not self.can_handle(next_url):
                    return next_url
                # Otherwise step 2 might be needed
                return await self.bypass(client, next_url)

        # In case step 2 requires another form submit (e.g. xreall/go)
        if res2.status_code == 200:
            soup2 = BeautifulSoup(res2.text, "html.parser")
            form2 = soup2.find("form")
            if form2:
                action2 = form2.get("action", "")
                post_url2 = urljoin(str(res2.url), action2)
                data2 = {}
                for inp in form2.find_all("input"):
                    name = inp.get("name")
                    val = inp.get("value", "")
                    if name:
                        data2[name] = val
                
                headers["Referer"] = str(res2.url)
                res3 = await client.post(post_url2, data=data2, headers=headers, follow_redirects=False)
                if res3.is_redirect:
                    loc3 = res3.headers.get("Location")
                    if loc3:
                        return urljoin(str(res2.url), loc3)

        return None
