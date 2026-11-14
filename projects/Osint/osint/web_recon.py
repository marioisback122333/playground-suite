"""
Web surface reconnaissance, robots.txt, security.txt, and technology stack fingerprinting.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional
import urllib.request
import urllib.error
import urllib.parse


@dataclass
class RobotsTxtInfo:
    present: bool = False
    url: Optional[str] = None
    disallowed_paths: List[str] = field(default_factory=list)
    allowed_paths: List[str] = field(default_factory=list)
    sitemaps: List[str] = field(default_factory=list)
    sensitive_paths_detected: List[str] = field(default_factory=list)


@dataclass
class SecurityTxtInfo:
    present: bool = False
    url: Optional[str] = None
    contact: Optional[str] = None
    policy: Optional[str] = None
    encryption: Optional[str] = None
    acknowledgments: Optional[str] = None
    hiring: Optional[str] = None
    expires: Optional[str] = None
    raw_entries: Dict[str, str] = field(default_factory=dict)


@dataclass
class TechFingerprint:
    name: str
    category: str  # CMS, Web Framework, Server, CDN/Proxy, Analytics, UI/CSS
    evidence: str


@dataclass
class WebReconResult:
    target_url: str
    host: str
    status_code: Optional[int] = None
    title: Optional[str] = None
    technologies: List[TechFingerprint] = field(default_factory=list)
    robots_txt: Optional[RobotsTxtInfo] = None
    security_txt: Optional[SecurityTxtInfo] = None
    sitemap_present: bool = False
    sitemap_url: Optional[str] = None
    cookies: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_url": self.target_url,
            "host": self.host,
            "status_code": self.status_code,
            "title": self.title,
            "technologies": [
                {"name": t.name, "category": t.category, "evidence": t.evidence}
                for t in self.technologies
            ],
            "robots_txt": {
                "present": self.robots_txt.present,
                "url": self.robots_txt.url,
                "disallowed_paths": self.robots_txt.disallowed_paths,
                "allowed_paths": self.robots_txt.allowed_paths,
                "sitemaps": self.robots_txt.sitemaps,
                "sensitive_paths_detected": self.robots_txt.sensitive_paths_detected,
            } if self.robots_txt else None,
            "security_txt": {
                "present": self.security_txt.present,
                "url": self.security_txt.url,
                "contact": self.security_txt.contact,
                "policy": self.security_txt.policy,
                "encryption": self.security_txt.encryption,
                "acknowledgments": self.security_txt.acknowledgments,
                "hiring": self.security_txt.hiring,
                "expires": self.security_txt.expires,
            } if self.security_txt else None,
            "sitemap_present": self.sitemap_present,
            "sitemap_url": self.sitemap_url,
            "cookies": self.cookies,
            "errors": self.errors,
        }


# High interest sensitive path substrings in robots.txt
SENSITIVE_KEYWORDS = [
    "admin", "login", "auth", "dashboard", "portal", "api", "v1", "v2",
    "private", "secret", "backup", "db", "config", "staging", "test",
    "internal", "wp-admin", "user", "console", "cpanel", "phpmyadmin",
]

# Signatures for tech stack detection (name, category, regex/substring in body or header)
TECH_SIGNATURES = [
    # CMS / Engines
    ("WordPress", "CMS", re.compile(r"wp-content|wp-includes|generator[\"'] content=[\"']WordPress", re.I)),
    ("Shopify", "E-Commerce", re.compile(r"cdn\.shopify\.com|Shopify\.theme", re.I)),
    ("Drupal", "CMS", re.compile(r"Drupal\.settings|generator[\"'] content=[\"']Drupal", re.I)),
    ("Joomla", "CMS", re.compile(r"generator[\"'] content=[\"']Joomla", re.I)),
    ("Ghost", "CMS", re.compile(r"ghost-portal|generator[\"'] content=[\"']Ghost", re.I)),
    # Frontend Frameworks
    ("React", "Frontend Framework", re.compile(r"react-root|_reactRootContainer|__NEXT_DATA__|data-reactroot", re.I)),
    ("Next.js", "Frontend Framework", re.compile(r"__NEXT_DATA__|_next/static", re.I)),
    ("Vue.js", "Frontend Framework", re.compile(r"data-v-[0-9a-fA-F]|__NUXT__|vue\.min\.js", re.I)),
    ("Nuxt.js", "Frontend Framework", re.compile(r"__NUXT__|_nuxt/", re.I)),
    ("Angular", "Frontend Framework", re.compile(r"ng-version|ng-app|<app-root>", re.I)),
    # Backend Frameworks
    ("Django", "Backend Framework", re.compile(r"csrfmiddlewaretoken", re.I)),
    ("Ruby on Rails", "Backend Framework", re.compile(r"csrf-param[\"'] content=[\"']authenticity_token", re.I)),
    ("Laravel", "Backend Framework", re.compile(r"laravel_session|XSRF-TOKEN.*laravel", re.I)),
    # CSS / UI
    ("Tailwind CSS", "UI Framework", re.compile(r"tailwind|\b(?:flex|grid|hidden|px-\d|py-\d|bg-\w+-\d+)\b", re.I)),
    ("Bootstrap", "UI Framework", re.compile(
        r"bootstrap(?:\.min)?\.(?:css|js)|class=[\"'][^\"']*\b(?:btn-primary|navbar-brand|container-fluid)\b",
        re.I
    )),
    ("FontAwesome", "Icon Font", re.compile(r"font-awesome|fontawesome|fa-[a-z0-9-]+", re.I)),
    # Analytics / Tracking
    ("Google Analytics", "Analytics", re.compile(
        r"google-analytics\.com/analytics\.js|gtag\('config'|googletagmanager\.com/gtag/js\?id=G-",
        re.I
    )),
    ("Google Tag Manager", "Analytics", re.compile(r"googletagmanager\.com/gtm\.js", re.I)),
    ("Hotjar", "Analytics", re.compile(r"static\.hotjar\.com", re.I)),
    ("Sentry", "Error Tracking", re.compile(r"sentry\.io|browser\.sentry-cdn\.com", re.I)),
    # CAPTCHA / Bot Defense
    ("Cloudflare Turnstile", "Security", re.compile(r"challenges\.cloudflare\.com/turnstile", re.I)),
    ("Google reCAPTCHA", "Security", re.compile(r"recaptcha/api\.js|g-recaptcha", re.I)),
    ("hCaptcha", "Security", re.compile(r"hcaptcha\.com/1/api\.js", re.I)),
]


class WebRecon:
    """Performs web reconnaissance, technology fingerprinting, robots/security.txt auditing."""

    def __init__(self, timeout: float = 3.0):
        self.timeout = timeout

    def _fetch_url(self, url: str) -> tuple[Optional[int], Dict[str, str], str]:
        """Performs a GET request returning (status_code, headers, body)."""
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status = resp.status
                headers = {k: v for k, v in resp.headers.items()}
                body = resp.read().decode("utf-8", errors="ignore")
                return status, headers, body
        except urllib.error.HTTPError as e:
            headers = {k: v for k, v in e.headers.items()} if hasattr(e, "headers") else {}
            body = e.read().decode("utf-8", errors="ignore") if hasattr(e, "read") else ""
            return e.code, headers, body
        except Exception:
            return None, {}, ""

    def inspect_robots_txt(self, base_url: str) -> RobotsTxtInfo:
        """Fetches and analyzes robots.txt file."""
        robots_url = f"{base_url.rstrip('/')}/robots.txt"
        info = RobotsTxtInfo(url=robots_url)
        status, _, body = self._fetch_url(robots_url)

        if status == 200 and body and "user-agent:" in body.lower():
            info.present = True
            for line in body.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if ":" in line:
                    key, val = line.split(":", 1)
                    key = key.strip().lower()
                    val = val.strip()
                    if key == "disallow" and val:
                        info.disallowed_paths.append(val)
                        if any(kw in val.lower() for kw in SENSITIVE_KEYWORDS):
                            info.sensitive_paths_detected.append(val)
                    elif key == "allow" and val:
                        info.allowed_paths.append(val)
                    elif key == "sitemap" and val:
                        info.sitemaps.append(val)

        return info

    def inspect_security_txt(self, base_url: str) -> SecurityTxtInfo:
        """Checks for RFC 9116 security.txt at /.well-known/security.txt and /security.txt."""
        info = SecurityTxtInfo()
        endpoints = [
            f"{base_url.rstrip('/')}/.well-known/security.txt",
            f"{base_url.rstrip('/')}/security.txt"
        ]

        for ep in endpoints:
            status, _, body = self._fetch_url(ep)
            if status == 200 and body and "contact:" in body.lower():
                info.present = True
                info.url = ep
                for line in body.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if ":" in line:
                        k, v = line.split(":", 1)
                        k = k.strip().lower()
                        v = v.strip()
                        info.raw_entries[k] = v
                        if k == "contact" and not info.contact:
                            info.contact = v
                        elif k == "policy" and not info.policy:
                            info.policy = v
                        elif k == "encryption" and not info.encryption:
                            info.encryption = v
                        elif k == "acknowledgments" and not info.acknowledgments:
                            info.acknowledgments = v
                        elif k == "hiring" and not info.hiring:
                            info.hiring = v
                        elif k == "expires" and not info.expires:
                            info.expires = v
                break

        return info

    def inspect_sitemap(self, base_url: str) -> tuple[bool, Optional[str]]:
        """Checks if /sitemap.xml is accessible."""
        sitemap_url = f"{base_url.rstrip('/')}/sitemap.xml"
        status, _, body = self._fetch_url(sitemap_url)
        if status == 200 and body and ("<urlset" in body.lower() or "<sitemapindex" in body.lower()):
            return True, sitemap_url
        return False, None

    def fingerprint_technologies(
        self,
        headers: Dict[str, str],
        body: str
    ) -> List[TechFingerprint]:
        """Detects web technologies from HTTP response headers and HTML body."""
        found: List[TechFingerprint] = []
        seen = set()

        # 1. Server headers
        server = headers.get("Server") or headers.get("server")
        if server:
            server_clean = server.strip()
            found.append(TechFingerprint(
                name=server_clean, category="Web Server", evidence=f"Header: Server={server_clean}"
            ))
            seen.add(server_clean.lower())

        powered_by = headers.get("X-Powered-By") or headers.get("x-powered-by")
        if powered_by:
            pb_clean = powered_by.strip()
            found.append(TechFingerprint(
                name=pb_clean, category="Backend Framework", evidence=f"Header: X-Powered-By={pb_clean}"
            ))
            seen.add(pb_clean.lower())

        # CDN detection from headers
        headers_lower = {k.lower(): v for k, v in headers.items()}
        if "cf-ray" in headers_lower:
            found.append(TechFingerprint(name="Cloudflare CDN", category="CDN / Cloud", evidence="Header: CF-RAY"))
            seen.add("cloudflare")
        if "x-amz-cf-id" in headers_lower:
            found.append(TechFingerprint(
                name="Amazon CloudFront", category="CDN / Cloud", evidence="Header: X-Amz-Cf-Id"
            ))
            seen.add("cloudfront")
        if "x-fastly-request-id" in headers_lower:
            found.append(TechFingerprint(
                name="Fastly", category="CDN / Cloud", evidence="Header: X-Fastly-Request-Id"
            ))
            seen.add("fastly")
        if "x-vercel-id" in headers_lower:
            found.append(TechFingerprint(
                name="Vercel", category="Cloud Hosting", evidence="Header: X-Vercel-Id"
            ))
            seen.add("vercel")

        # 2. Body signatures
        for name, category, pattern in TECH_SIGNATURES:
            if name.lower() not in seen:
                match = pattern.search(body)
                if match:
                    found.append(TechFingerprint(
                        name=name, category=category, evidence=f"Pattern: {match.group(0)[:50]}"
                    ))
                    seen.add(name.lower())

        return found

    def scan(self, target: str) -> WebReconResult:
        """Executes complete web attack surface reconnaissance."""
        clean = target.strip()
        if not clean.startswith(("http://", "https://")):
            base_url = f"https://{clean}"
            host = clean.split("/")[0]
        else:
            base_url = clean
            host = urllib.parse.urlparse(clean).netloc.split(":")[0]

        result = WebReconResult(target_url=base_url, host=host)

        status, headers, body = self._fetch_url(base_url)
        if status is None:
            # Fallback to HTTP if HTTPS failed
            if base_url.startswith("https://"):
                base_url = "http://" + base_url[8:]
                result.target_url = base_url
                status, headers, body = self._fetch_url(base_url)

        result.status_code = status

        if status is not None:
            # Extract title
            title_match = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
            if title_match:
                result.title = title_match.group(1).strip()

            # Cookies inspection
            set_cookie = headers.get("Set-Cookie") or headers.get("set-cookie")
            if set_cookie:
                for cookie_str in set_cookie.split(","):
                    c_parts = [p.strip() for p in cookie_str.split(";")]
                    if c_parts:
                        c_name = c_parts[0].split("=")[0] if "=" in c_parts[0] else c_parts[0]
                        has_httponly = any(p.lower() == "httponly" for p in c_parts)
                        has_secure = any(p.lower() == "secure" for p in c_parts)
                        samesite = next((p.split("=")[1] for p in c_parts if p.lower().startswith("samesite=")), None)
                        result.cookies.append({
                            "name": c_name,
                            "http_only": has_httponly,
                            "secure": has_secure,
                            "samesite": samesite,
                        })

            # Fingerprint tech stack
            result.technologies = self.fingerprint_technologies(headers, body)

            # Robots.txt
            result.robots_txt = self.inspect_robots_txt(base_url)

            # Security.txt
            result.security_txt = self.inspect_security_txt(base_url)

            # Sitemap
            has_sitemap, sitemap_url = self.inspect_sitemap(base_url)
            result.sitemap_present = has_sitemap
            result.sitemap_url = sitemap_url

        else:
            result.errors.append(f"Unable to connect to web server at {base_url}")

        return result
