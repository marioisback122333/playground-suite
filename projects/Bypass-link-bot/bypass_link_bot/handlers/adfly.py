"""Handler for Adf.ly and its network mirrors."""

import re
import base64
from typing import Optional, List
from urllib.parse import urlparse
import httpx
from bypass_link_bot.handlers.base import BaseHandler


class AdFlyHandler(BaseHandler):
    name: str = "Adfly"
    priority: int = 80
    supported_domains: List[str] = [
        "adf.ly", "q.gs", "j.gs", "u.bb", "ay.gy", 
        "atominik.com", "tinyium.com", "threadsphere.bid",
        "riffhold.com", "yobuilder.com", "microify.com"
    ]

    def can_handle(self, url: str) -> bool:
        netloc = urlparse(url).netloc.lower().split(":")[0]
        return any(netloc == domain or netloc.endswith("." + domain) for domain in self.supported_domains)

    @staticmethod
    def decode_ysmm(ysmm: str) -> Optional[str]:
        """Decode the AdFly ysmm obfuscated token."""
        try:
            left = []
            right = []
            for i in range(len(ysmm)):
                if i % 2 == 0:
                    left.append(ysmm[i])
                else:
                    right.insert(0, ysmm[i])
            
            encoded = left + right
            i = 0
            while i < len(encoded):
                if encoded[i].isdigit():
                    for j in range(i + 1, len(encoded)):
                        if encoded[j].isdigit():
                            s = int(encoded[i]) ^ int(encoded[j])
                            if s < 10:
                                encoded[i] = str(s)
                            i = j
                            break
                i += 1
                
            encoded_str = "".join(encoded)
            decoded_bytes = base64.b64decode(encoded_str.encode("latin1", errors="ignore"))
            decoded = decoded_bytes.decode("latin1", errors="ignore")
            
            # AdFly standard payload is padded by 16 chars at start and end
            if len(decoded) > 32:
                candidate = decoded[16:-16]
            else:
                candidate = decoded

            # Look for URL in candidate or full decoded
            match = re.search(r"https?://[^\s\"']+", candidate)
            if match:
                return match.group(0)
            
            match_full = re.search(r"https?://[^\s\"']+", decoded)
            if match_full:
                return match_full.group(0)
            
            return None
        except Exception:
            return None

    async def bypass(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        response = await client.get(url, follow_redirects=True)
        html = response.text
        
        # Check for ysmm variable in script
        match = re.search(r"(?:var\s+)?ysmm\s*=\s*['\"]([^'\"]+)['\"]", html)
        if match:
            ysmm = match.group(1)
            target = self.decode_ysmm(ysmm)
            if target and target.startswith("http"):
                return target

        # Check for direct redirect or destination meta/JS
        match_dest = re.search(r"destinationUrl\s*=\s*['\"]([^'\"]+)['\"]", html)
        if match_dest:
            return match_dest.group(1)

        # If redirected to a different domain already
        if str(response.url) != url and not self.can_handle(str(response.url)):
            return str(response.url)

        return None
