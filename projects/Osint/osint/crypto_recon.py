"""
Cryptocurrency address identification and cryptographic hash recognition module.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional


@dataclass
class CryptoReconResult:
    target: str
    category: str  # "cryptocurrency" or "hash" or "unknown"
    identified_types: List[str] = field(default_factory=list)
    primary_type: Optional[str] = None
    is_valid_format: bool = False
    details: Dict[str, Any] = field(default_factory=dict)
    explorer_urls: List[Dict[str, str]] = field(default_factory=list)
    security_notes: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target": self.target,
            "category": self.category,
            "identified_types": self.identified_types,
            "primary_type": self.primary_type,
            "is_valid_format": self.is_valid_format,
            "details": self.details,
            "explorer_urls": self.explorer_urls,
            "security_notes": self.security_notes,
            "error": self.error,
        }


# Base58 character set
BASE58_ALPHABET = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
BECH32_ALPHABET = set("qpzry9x8gf2tvdw0s3jn54khce6mua7l")


class CryptoRecon:
    """Identifies cryptocurrency wallet addresses and cryptographic hash algorithms."""

    @staticmethod
    def _is_base58(s: str) -> bool:
        return bool(s) and set(s).issubset(BASE58_ALPHABET)

    @staticmethod
    def _is_bech32_chars(s: str) -> bool:
        return bool(s) and set(s.lower()).issubset(BECH32_ALPHABET)

    @staticmethod
    def _keccak256_hex(data: bytes) -> str:
        RC = [
            0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
            0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
            0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
            0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
            0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
            0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008
        ]
        rate_bytes = 136
        pad_len = rate_bytes - (len(data) % rate_bytes)
        padded = data + (b'\x81' if pad_len == 1 else (b'\x01' + b'\x00' * (pad_len - 2) + b'\x80'))
        state = [0] * 25
        rot = [
            [0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
            [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]
        ]
        for offset in range(0, len(padded), rate_bytes):
            block = padded[offset:offset + rate_bytes]
            for i in range(17):
                state[i] ^= int.from_bytes(block[i*8:(i+1)*8], 'little')
            for round_idx in range(24):
                C = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
                D = [
                    C[(x + 4) % 5] ^ (((C[(x + 1) % 5] << 1) | (C[(x + 1) % 5] >> 63)) & 0xFFFFFFFFFFFFFFFF)
                    for x in range(5)
                ]
                for x in range(5):
                    for y in range(5):
                        state[x + 5 * y] ^= D[x]
                B = [0] * 25
                for x in range(5):
                    for y in range(5):
                        r_val = rot[x][y]
                        val = state[x + 5 * y]
                        rot_expr = ((val << r_val) | (val >> (64 - r_val))) & 0xFFFFFFFFFFFFFFFF
                        B[y + 5 * ((2 * x + 3 * y) % 5)] = rot_expr if r_val else val
                for x in range(5):
                    for y in range(5):
                        state[x + 5 * y] = B[x + 5 * y] ^ ((~B[(x + 1) % 5 + 5 * y]) & B[(x + 2) % 5 + 5 * y])
                state[0] ^= RC[round_idx]
        out = bytearray()
        for i in range(4):
            out.extend(state[i].to_bytes(8, 'little'))
        return out.hex()

    @staticmethod
    def verify_eth_checksum(address: str) -> Optional[bool]:
        """Validates EIP-55 checksum for Ethereum addresses."""
        if not re.match(r"^0x[0-9a-fA-F]{40}$", address):
            return None
        addr = address[2:]
        # If all lowercase or all uppercase, checksum isn't applied
        if addr.islower() or addr.isupper():
            return None
        keccak_hex = CryptoRecon._keccak256_hex(addr.lower().encode("utf-8"))
        for i, ch in enumerate(addr):
            if ch.isalpha():
                val = int(keccak_hex[i], 16)
                if (val >= 8 and ch.islower()) or (val < 8 and ch.isupper()):
                    return False
        return True

    def scan(self, target: str) -> CryptoReconResult:
        clean = target.strip()
        result = CryptoReconResult(target=clean, category="unknown")

        if not clean:
            result.error = "Target string is empty"
            return result

        # 1. Check for Cryptocurrency addresses
        # Ethereum & EVM
        if re.match(r"^0x[0-9a-fA-F]{40}$", clean):
            result.category = "cryptocurrency"
            result.primary_type = "Ethereum (ERC-20 / EVM Compatible)"
            result.identified_types = ["Ethereum", "BNB Smart Chain", "Polygon", "Arbitrum", "Optimism", "Base"]
            result.is_valid_format = True
            is_valid_cs = self.verify_eth_checksum(clean)
            cs_status = "Not formatted with EIP-55 checksum" if is_valid_cs is None else (
                "Valid EIP-55 checksum" if is_valid_cs else "Invalid EIP-55 checksum"
            )
            result.details = {
                "blockchain": "Ethereum / EVM",
                "address_length": len(clean),
                "eip55_checksum": cs_status,
            }
            result.explorer_urls = [
                {"name": "Etherscan", "url": f"https://etherscan.io/address/{clean}"},
                {"name": "BscScan", "url": f"https://bscscan.com/address/{clean}"},
                {"name": "PolygonScan", "url": f"https://polygonscan.com/address/{clean}"},
            ]
            return result

        # Bitcoin Bech32 (SegWit / Taproot)
        if clean.lower().startswith("bc1"):
            hrp_part = clean[:3].lower()
            data_part = clean[3:].lower()
            if hrp_part == "bc1" and 38 <= len(clean) <= 62 and self._is_bech32_chars(data_part):
                result.category = "cryptocurrency"
                is_taproot = clean.lower().startswith("bc1p")
                subtype = "Bitcoin Taproot (P2TR)" if is_taproot else "Bitcoin Native SegWit (P2WPKH/P2WSH)"
                result.primary_type = subtype
                result.identified_types = [subtype, "Bitcoin"]
                result.is_valid_format = True
                result.details = {
                    "blockchain": "Bitcoin",
                    "encoding": "Bech32 / Bech32m",
                    "prefix": clean[:4].lower(),
                }
                result.explorer_urls = [
                    {"name": "Mempool.space", "url": f"https://mempool.space/address/{clean}"},
                    {"name": "Blockchain.com", "url": f"https://www.blockchain.com/explorer/addresses/btc/{clean}"},
                ]
                return result

        # Bitcoin Legacy / P2SH
        if 26 <= len(clean) <= 35 and self._is_base58(clean):
            if clean.startswith("1"):
                result.category = "cryptocurrency"
                result.primary_type = "Bitcoin Legacy (P2PKH)"
                result.identified_types = ["Bitcoin Legacy (P2PKH)"]
                result.is_valid_format = True
                result.details = {"blockchain": "Bitcoin", "format": "P2PKH (Legacy Base58)"}
                result.explorer_urls = [
                    {"name": "Mempool.space", "url": f"https://mempool.space/address/{clean}"},
                    {"name": "Blockchain.com", "url": f"https://www.blockchain.com/explorer/addresses/btc/{clean}"},
                ]
                return result
            elif clean.startswith("3"):
                result.category = "cryptocurrency"
                result.primary_type = "Bitcoin Script Hash (P2SH)"
                result.identified_types = ["Bitcoin P2SH", "Litecoin P2SH"]
                result.is_valid_format = True
                result.details = {"blockchain": "Bitcoin / Litecoin", "format": "P2SH"}
                result.explorer_urls = [
                    {"name": "Mempool.space", "url": f"https://mempool.space/address/{clean}"},
                    {"name": "Blockchain.com", "url": f"https://www.blockchain.com/explorer/addresses/btc/{clean}"},
                ]
                return result

        # Tron (TRC-20 / TRX)
        if len(clean) == 34 and clean.startswith("T") and self._is_base58(clean):
            result.category = "cryptocurrency"
            result.primary_type = "Tron Address (TRC-10 / TRC-20)"
            result.identified_types = ["Tron (TRX)", "TRC-20 Token (e.g. USDT)"]
            result.is_valid_format = True
            result.details = {"blockchain": "Tron", "encoding": "Base58Check"}
            result.explorer_urls = [
                {"name": "Tronscan", "url": f"https://tronscan.org/#/address/{clean}"},
            ]
            return result

        # Dogecoin
        if len(clean) == 34 and clean.startswith("D") and self._is_base58(clean):
            result.category = "cryptocurrency"
            result.primary_type = "Dogecoin Address (DOGE)"
            result.identified_types = ["Dogecoin"]
            result.is_valid_format = True
            result.details = {"blockchain": "Dogecoin", "format": "P2PKH"}
            result.explorer_urls = [
                {"name": "Dogechain", "url": f"https://dogechain.info/address/{clean}"},
            ]
            return result

        # Ripple / XRP
        if 25 <= len(clean) <= 35 and clean.startswith("r") and self._is_base58(clean):
            result.category = "cryptocurrency"
            result.primary_type = "Ripple Account (XRP)"
            result.identified_types = ["Ripple (XRP)"]
            result.is_valid_format = True
            result.details = {"blockchain": "XRP Ledger", "format": "Ripple Base58"}
            result.explorer_urls = [
                {"name": "XRP Scan", "url": f"https://xrpscan.com/account/{clean}"},
            ]
            return result

        is_hex_hash = bool(re.match(r"^[0-9a-fA-F]{32}$|^[0-9a-fA-F]{40}$|^[0-9a-fA-F]{64}$", clean))
        is_solana = (
            not is_hex_hash
            and 32 <= len(clean) <= 44
            and self._is_base58(clean)
            and not clean.startswith(("1", "3", "0x"))
        )
        if is_solana:
            # Check if likely Solana address
            result.category = "cryptocurrency"
            result.primary_type = "Solana Address"
            result.identified_types = ["Solana", "Base58 Public Key"]
            result.is_valid_format = True
            result.details = {"blockchain": "Solana", "encoding": "Base58"}
            result.explorer_urls = [
                {"name": "Solscan", "url": f"https://solscan.io/account/{clean}"},
                {"name": "Solana Explorer", "url": f"https://explorer.solana.com/address/{clean}"},
            ]
            return result

        # Monero
        if (len(clean) == 95 or len(clean) == 106) and clean.startswith(("4", "8")) and self._is_base58(clean):
            result.category = "cryptocurrency"
            result.primary_type = "Monero (XMR)"
            result.identified_types = ["Monero Standard Address" if clean.startswith("4") else "Monero Subaddress"]
            result.is_valid_format = True
            result.details = {"blockchain": "Monero", "privacy": "Untraceable / Stealth Address"}
            result.explorer_urls = [
                {"name": "XMRChain", "url": f"https://xmrchain.net/search?value={clean}"},
            ]
            return result

        # 2. Check for Cryptographic Hashes
        is_hex = bool(re.match(r"^[0-9a-fA-F]+$", clean))
        length = len(clean)

        if is_hex:
            result.category = "hash"
            result.is_valid_format = True
            if length == 32:
                result.primary_type = "MD5 / NTLM Hash"
                result.identified_types = ["MD5", "NTLM", "MD4", "LM"]
                result.security_notes.append(
                    "MD5 has known collision vulnerabilities and should not be used for security."
                )
                result.details = {"bit_length": 128, "algorithm_family": "MD4 / MD5"}
                return result
            elif length == 40:
                result.primary_type = "SHA-1 Hash"
                result.identified_types = ["SHA-1", "RIPEMD-160"]
                result.security_notes.append("SHA-1 is cryptographically broken (SHAttered attack) and deprecated.")
                result.details = {"bit_length": 160, "algorithm_family": "SHA-1"}
                return result
            elif length == 64:
                result.primary_type = "SHA-256 Hash"
                result.identified_types = ["SHA-256", "Keccak-256", "HMAC-SHA256"]
                result.security_notes.append("SHA-256 is strong and widely used in Bitcoin and TLS certificates.")
                result.details = {"bit_length": 256, "algorithm_family": "SHA-2 / SHA-3"}
                return result
            elif length == 128:
                result.primary_type = "SHA-512 Hash"
                result.identified_types = ["SHA-512", "Whirlpool"]
                result.security_notes.append("SHA-512 provides 512 bits of cryptographic security.")
                result.details = {"bit_length": 512, "algorithm_family": "SHA-2"}
                return result

        # Bcrypt hash pattern
        if re.match(r"^\$2[aby]?\$\d{2}\$[./A-Za-z0-9]{53}$", clean):
            result.category = "hash"
            result.primary_type = "Bcrypt Hash"
            result.identified_types = ["Bcrypt (Blowfish)"]
            result.is_valid_format = True
            result.details = {"cost_factor": clean.split("$")[2], "algorithm_family": "Bcrypt password hash"}
            return result

        result.error = f"Unrecognized cryptocurrency address or hash: '{clean}'"
        return result
