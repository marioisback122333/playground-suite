"""Handler for step-by-step ad shorteners, intermediary blogs, and safelinks."""

import re
import json
import base64
from typing import Optional, List, Tuple
from urllib.parse import urlparse, urljoin, parse_qs, unquote
import httpx
from bs4 import BeautifulSoup
from bypass_link_bot.handlers.base import BaseHandler


# Ad network and tracker domains to ignore when picking next step links
IGNORED_DOMAINS = {
    "facebook.com", "twitter.com", "x.com", "instagram.com", "telegram.me",
    "t.me", "whatsapp.com", "googleads.g.doubleclick.net", "doubleclick.net",
    "googlesyndication.com", "adservice.google.com", "adsterra.com", "popads.net",
    "onclickprediction.com", "propellerads.com", "exoclick.com", "adcash.com",
    "youtube.com", "pinterest.com", "linkedin.com"
}

# Regex to detect step-by-step ad markers in text
STEP_TEXT_PATTERNS = [
    re.compile(r"step\s*\d+\s*(?:of|/)\s*\d+", re.I),
    re.compile(r"step\s*\d+", re.I),
    re.compile(r"click\s+here\s+to\s+continue", re.I),
    re.compile(r"click\s+to\s+continue", re.I),
    re.compile(r"continue\s+to\s+next\s+step", re.I),
    re.compile(r"verifying\s+link", re.I),
    re.compile(r"human\s+verification", re.I),
    re.compile(r"dual\s+tap(?:\s+rapid)?", re.I),
    re.compile(r"scroll\s+down\s+(?:and|to)\s+click", re.I),
    re.compile(r"your\s+link\s+is\s+(?:almost\s+)?ready", re.I),
    re.compile(r"generating\s+link", re.I),
    re.compile(r"get\s+link", re.I),
    re.compile(r"generate\s+link", re.I),
    re.compile(r"proceed\s+to\s+link", re.I),
    re.compile(r"destination\s+link", re.I),
    re.compile(r"direct\s+link", re.I),
    re.compile(r"download\s+link", re.I),
    re.compile(r"skip\s+ad(?:vertisement)?", re.I),
]

# Button text matching for step links
STEP_BUTTON_TEXT = re.compile(
    r"^(?:click\s+here\s+to\s+)?(?:continue|next(?:\s+step)?|step\s*\d+|get\s+link|generate\s+link|download\s+link|direct\s+link|proceed|verify(?:\s+link)?|dual\s+tap|skip\s+ad|go\s+to\s+link|final\s+link)$",
    re.I
)

# Button or link ID / class names for step navigation
STEP_ATTR_PATTERNS = re.compile(
    r"(?:get[-_]?link|btn[-_]?next|btn[-_]?continue|btn[-_]?step|next[-_]?step|step[-_]?btn|download[-_]?btn|real[-_]?link|target[-_]?link|final[-_]?link|btn[-_]?main|continu|f[-_]?btn|go[-_]?link)",
    re.I
)


def unpack_packer(js: str) -> str:
    """Unpack Dean Edwards packed JavaScript code (eval(function(p,a,c,k,e,r/d)...))."""
    pattern = r"eval\(function\([pP],[aA],[cC],[kK],[eE],[rRdD]\)\s*\{.*?\}\s*\(\s*['\"](.*?)['\"]\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*['\"](.*?)['\"]\.split\(['\"]\|['\"]\)"
    matches = list(re.finditer(pattern, js, re.DOTALL))
    if not matches:
        return js

    result = js
    for m in matches:
        payload, a_str, c_str, k_str = m.group(1), m.group(2), m.group(3), m.group(4)
        a = int(a_str)
        k = k_str.split("|")

        def decode_word(word: str) -> str:
            chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
            val = 0
            for ch in word:
                idx = chars.find(ch)
                if idx == -1 or idx >= a:
                    return word
                val = val * a + idx
            if val < len(k) and k[val]:
                return k[val]
            return word

        unpacked = re.sub(r"\b[0-9a-zA-Z]+\b", lambda match: decode_word(match.group(0)), payload)
        unpacked = unpacked.replace(r"\'", "'").replace(r'\"', '"')
        result = result.replace(m.group(0), unpacked)
    return result


def is_ad_domain(url: str) -> bool:
    """Check if a URL belongs to a known ad network or tracker."""
    try:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == d or netloc.endswith("." + d) for d in IGNORED_DOMAINS)
    except Exception:
        return True


def extract_embedded_url(val: str) -> Optional[str]:
    """Check if a string or query param contains an embedded/encoded URL."""
    val = val.strip()
    if val.startswith("http://") or val.startswith("https://"):
        if not is_ad_domain(val):
            return val
    # Check Base64
    if len(val) >= 16 and re.match(r"^[A-Za-z0-9+/=]+$", val):
        try:
            padded = val + "=" * ((4 - len(val) % 4) % 4)
            dec = base64.b64decode(padded.encode()).decode("utf-8", errors="ignore").strip()
            if dec.startswith("http://") or dec.startswith("https://"):
                if not is_ad_domain(dec):
                    return dec
        except Exception:
            pass
    return None


class MultiStepAdHandler(BaseHandler):
    """Handler for websites with step-by-step ads across one or more pages."""
    name: str = "MultiStepAd"
    priority: int = 68  # Higher than generic and file hosters

    def can_handle(self, url: str) -> bool:
        # Can inspect any HTTP/HTTPS URL
        return url.startswith("http://") or url.startswith("https://")

    def _is_step_page(self, soup: BeautifulSoup, html: str) -> bool:
        """Determine if the page is an ad step / intermediary page."""
        # 1. Check text content for step indicators
        page_text = soup.get_text(separator=" ", strip=True)
        for pattern in STEP_TEXT_PATTERNS:
            if pattern.search(page_text):
                return True

        # 2. Check for AdLinkFly / step forms
        if soup.find("form", id=["go-link", "landing", "before-captcha"]):
            return True
        if soup.find("form", action=re.compile(r"/links/(?:go|verify|next)", re.I)):
            return True

        # 3. Check for app_vars or step scripts
        if "app_vars" in html or "targetUrl" in html or "safelink" in html:
            return True

        # 4. Check for buttons/links with step IDs or classes
        if soup.find(id=STEP_ATTR_PATTERNS) or soup.find(class_=STEP_ATTR_PATTERNS):
            return True

        return False

    async def _solve_adlinkfly_form(
        self, client: httpx.AsyncClient, soup: BeautifulSoup, current_url: str, html: str
    ) -> Optional[str]:
        """Solve AdLinkFly AJAX endpoint (/links/go)."""
        go_form = soup.find("form", id="go-link") or soup.find("form", action=re.compile(r"/links/go", re.I))
        if not go_form and "/links/go" not in html and "app_vars" not in html:
            return None

        action = "/links/go"
        if go_form:
            action = go_form.get("action", "/links/go")
        post_url = urljoin(current_url, action)

        data = {}
        if go_form:
            for inp in go_form.find_all("input"):
                name = inp.get("name")
                val = inp.get("value", "")
                if name:
                    data[name] = val
        else:
            # Extract csrf and form tokens via regex
            csrf_match = re.search(r'["\']_csrfToken["\']\s*:\s*["\']([^"\']+)["\']', html)
            if csrf_match:
                data["_csrfToken"] = csrf_match.group(1)
            ad_match = re.search(r'["\']ad_form_data["\']\s*:\s*["\']([^"\']+)["\']', html)
            if ad_match:
                data["ad_form_data"] = ad_match.group(1)

        headers = {
            "Referer": current_url,
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }

        try:
            post_res = await client.post(post_url, data=data, headers=headers)
            if post_res.status_code == 200:
                try:
                    res_json = post_res.json()
                    target = res_json.get("url") or res_json.get("message")
                    if target and target.startswith("http") and not is_ad_domain(target):
                        return target
                except Exception:
                    pass
            elif post_res.is_redirect:
                loc = post_res.headers.get("Location")
                if loc:
                    return urljoin(current_url, loc)
        except Exception:
            pass

        return None

    async def _solve_step_form(
        self, client: httpx.AsyncClient, soup: BeautifulSoup, current_url: str
    ) -> Optional[Tuple[str, str]]:
        """Find and submit step-by-step form (landing, before-captcha, verify, step-2, etc.).
        
        Returns:
            Tuple of (next_url, next_html) if successful, or None.
        """
        # Find candidate step forms
        candidate_forms = []
        for form in soup.find_all("form"):
            form_id = form.get("id", "")
            form_class = " ".join(form.get("class", []))
            form_action = form.get("action", "")

            # Exclude search forms
            if "search" in form_id.lower() or "search" in form_action.lower():
                continue

            # Prioritize forms with step indicators
            score = 0
            if re.search(r"landing|verify|step|before-captcha|ad[-_]?form|link[-_]?view|next", f"{form_id} {form_class} {form_action}", re.I):
                score += 10
            
            # Check submit buttons inside form
            buttons = form.find_all(["button", "input"], attrs={"type": ["submit", "button", None]})
            for btn in buttons:
                btn_text = btn.get_text(strip=True) or btn.get("value", "")
                if STEP_BUTTON_TEXT.search(btn_text):
                    score += 15

            # Check hidden inputs
            for inp in form.find_all("input", type="hidden"):
                name = inp.get("name", "").lower()
                if any(k in name for k in ["csrf", "token", "step", "cpt", "alias", "task", "ad_form"]):
                    score += 5

            if score > 0:
                candidate_forms.append((score, form))

        candidate_forms.sort(key=lambda x: x[0], reverse=True)

        for _, form in candidate_forms:
            action = form.get("action", "")
            method = form.get("method", "POST").upper()
            post_url = urljoin(current_url, action) if action else current_url

            data = {}
            for inp in form.find_all("input"):
                name = inp.get("name")
                val = inp.get("value", "")
                if name:
                    data[name] = val

            # Also check select or textarea if any
            for sel in form.find_all("select"):
                name = sel.get("name")
                if name:
                    opt = sel.find("option", selected=True) or sel.find("option")
                    if opt and opt.get("value"):
                        data[name] = opt.get("value")

            headers = {
                "Referer": current_url,
                "Content-Type": "application/x-www-form-urlencoded",
            }

            try:
                if method == "GET":
                    res = await client.get(post_url, params=data, headers=headers, follow_redirects=True)
                else:
                    res = await client.post(post_url, data=data, headers=headers, follow_redirects=True)

                if res.status_code == 200:
                    next_url = str(res.url)
                    return next_url, res.text
            except Exception:
                pass

        return None

    def _extract_step_link(self, soup: BeautifulSoup, current_url: str) -> Optional[str]:
        """Extract next step URL from anchor tags or button data attributes."""
        # 1. Elements with ID/Class matching step patterns
        for el in soup.find_all(["a", "button", "div"], attrs={"id": STEP_ATTR_PATTERNS}):
            target = el.get("href") or el.get("data-href") or el.get("data-url") or el.get("data-link")
            if target and not target.startswith("#") and not target.startswith("javascript:"):
                resolved = urljoin(current_url, target.strip())
                if resolved != current_url and not is_ad_domain(resolved):
                    return resolved

        for el in soup.find_all(["a", "button", "div"], class_=STEP_ATTR_PATTERNS):
            target = el.get("href") or el.get("data-href") or el.get("data-url") or el.get("data-link")
            if target and not target.startswith("#") and not target.startswith("javascript:"):
                resolved = urljoin(current_url, target.strip())
                if resolved != current_url and not is_ad_domain(resolved):
                    return resolved

        # 2. Anchors with text matching step button patterns
        for a in soup.find_all("a"):
            text = a.get_text(strip=True)
            if STEP_BUTTON_TEXT.search(text):
                href = a.get("href") or a.get("data-href") or a.get("data-url")
                if href and not href.startswith("#") and not href.startswith("javascript:"):
                    resolved = urljoin(current_url, href.strip())
                    if resolved != current_url and not is_ad_domain(resolved):
                        return resolved

        # 3. Elements with data-url or data-href containing valid URLs
        for el in soup.find_all(attrs={"data-url": True}):
            cand = el["data-url"].strip()
            if cand.startswith("http://") or cand.startswith("https://"):
                if cand != current_url and not is_ad_domain(cand):
                    return cand

        for el in soup.find_all(attrs={"data-href": True}):
            cand = el["data-href"].strip()
            if cand.startswith("http://") or cand.startswith("https://"):
                if cand != current_url and not is_ad_domain(cand):
                    return cand

        return None

    def _extract_from_scripts(self, html: str, current_url: str) -> Optional[str]:
        """Extract next step URL from script variables, timer functions, or unpacked code."""
        # Unpack Dean Edwards packed JavaScript if present
        unpacked_html = unpack_packer(html)

        js_patterns = [
            r'targetUrl\s*=\s*["\'](https?://[^"\']+)["\']',
            r'nextUrl\s*=\s*["\'](https?://[^"\']+)["\']',
            r'redirectUrl\s*=\s*["\'](https?://[^"\']+)["\']',
            r'finalUrl\s*=\s*["\'](https?://[^"\']+)["\']',
            r'destination\s*=\s*["\'](https?://[^"\']+)["\']',
            r'the_link\s*=\s*["\'](https?://[^"\']+)["\']',
            r'download_url\s*=\s*["\'](https?://[^"\']+)["\']',
            r'safelink\s*=\s*["\'](https?://[^"\']+)["\']',
            r'window\.location(?:\.href)?\s*=\s*["\'](https?://[^"\']+)["\']',
            r'location\.replace\(["\'](https?://[^"\']+)["\']\)',
            r'location\.href\s*=\s*["\'](https?://[^"\']+)["\']',
            r'var\s+(?:url|link|href|uri)\s*=\s*["\'](https?://[^"\']+)["\']',
            r'href\s*:\s*["\'](https?://[^"\']+)["\']',
        ]

        for pattern in js_patterns:
            for match in re.finditer(pattern, unpacked_html, re.I):
                cand = match.group(1).replace("\\/", "/")
                if cand != current_url and not is_ad_domain(cand):
                    # Check if candidate has embedded destination query parameter
                    embedded = self._check_embedded_query(cand)
                    return embedded if embedded else cand

        # Check for atob base64 string
        atob_matches = re.findall(r'atob\(["\']([A-Za-z0-9+/=]{16,})["\']\)', unpacked_html)
        for b64 in atob_matches:
            cand = extract_embedded_url(b64)
            if cand and cand != current_url:
                return cand

        return None

    def _check_embedded_query(self, url: str) -> Optional[str]:
        """Check if URL query string contains embedded destination."""
        try:
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            for param in ["url", "dest", "target", "link", "go", "to", "r", "download", "u"]:
                if param in qs:
                    val = qs[param][0]
                    cand = extract_embedded_url(val)
                    if cand:
                        return cand
        except Exception:
            pass
        return None

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        """Navigate step-by-step through ad pages until target or next hop is reached."""
        current_url = url
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": "https://google.com/",
        }

        # Step loop: handle up to 4 chained internal steps within this single handler execution
        visited_urls = set()
        max_internal_steps = 4

        for step_idx in range(max_internal_steps):
            if current_url in visited_urls:
                break
            visited_urls.add(current_url)

            # Fetch page
            try:
                res = await client.get(current_url, headers=headers, follow_redirects=True)
            except Exception:
                return None

            final_page_url = str(res.url)
            html = res.text
            soup = BeautifulSoup(html, "html.parser")

            # Check if this page is an ad step page
            is_step = self._is_step_page(soup, html)

            # If page redirected to a completely different external domain that is NOT a step ad,
            # we may already have reached the destination
            if not is_step and final_page_url != url:
                parsed_orig = urlparse(url).netloc.lower()
                parsed_curr = urlparse(final_page_url).netloc.lower()
                if parsed_orig != parsed_curr:
                    return final_page_url

            if not is_step:
                # Not an ad step page, let subsequent handlers process
                return None

            # Update referer for next request
            headers["Referer"] = final_page_url

            # 1. Try AdLinkFly AJAX
            adlink_target = await self._solve_adlinkfly_form(client, soup, final_page_url, html)
            if adlink_target and adlink_target != url:
                return adlink_target

            # 2. Try JavaScript target or unpacked code
            script_target = self._extract_from_scripts(html, final_page_url)
            if script_target and script_target != url:
                return script_target

            # 3. Try Step Links (Next, Continue, Get Link, etc.)
            link_target = self._extract_step_link(soup, final_page_url)
            if link_target and link_target != url:
                return link_target

            # 4. Try Step Form Submission (landing form, verify form, step 2 form)
            form_result = await self._solve_step_form(client, soup, final_page_url)
            if form_result:
                next_url, next_html = form_result
                if next_url != current_url:
                    current_url = next_url
                    continue
                else:
                    # Form submitted to same URL; re-evaluate next_html
                    soup = BeautifulSoup(next_html, "html.parser")
                    adlink_target = await self._solve_adlinkfly_form(client, soup, next_url, next_html)
                    if adlink_target and adlink_target != url:
                        return adlink_target
                    script_target = self._extract_from_scripts(next_html, next_url)
                    if script_target and script_target != url:
                        return script_target
                    link_target = self._extract_step_link(soup, next_url)
                    if link_target and link_target != url:
                        return link_target

            # Could not advance further in step sequence
            break

        return current_url if current_url != url else None
