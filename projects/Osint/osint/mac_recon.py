"""
MAC address reconnaissance, vendor OUI resolution, and interface classification.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, Optional

# Comprehensive database of top Organizationally Unique Identifiers (OUIs)
OUI_DATABASE: Dict[str, str] = {
    # Apple
    "00:03:93": "Apple, Inc.",
    "00:05:02": "Apple, Inc.",
    "00:0A:27": "Apple, Inc.",
    "00:10:FA": "Apple, Inc.",
    "00:1E:C2": "Apple, Inc.",
    "00:25:00": "Apple, Inc.",
    "00:26:BB": "Apple, Inc.",
    "3C:07:54": "Apple, Inc.",
    "40:6C:8F": "Apple, Inc.",
    "48:D7:05": "Apple, Inc.",
    "AC:DE:48": "Apple, Inc.",
    "F4:F9:51": "Apple, Inc.",
    # Cisco
    "00:00:0C": "Cisco Systems, Inc.",
    "00:01:42": "Cisco Systems, Inc.",
    "00:01:43": "Cisco Systems, Inc.",
    "00:01:C7": "Cisco Systems, Inc.",
    "00:05:9A": "Cisco Systems, Inc.",
    "00:0C:85": "Cisco Systems, Inc.",
    "00:1D:70": "Cisco Systems, Inc.",
    "00:24:97": "Cisco Systems, Inc.",
    "00:40:96": "Cisco Systems, Inc.",
    # Intel
    "00:02:B3": "Intel Corporation",
    "00:03:47": "Intel Corporation",
    "00:04:23": "Intel Corporation",
    "00:0E:0C": "Intel Corporation",
    "00:13:02": "Intel Corporation",
    "00:1B:21": "Intel Corporation",
    "A4:4C:C8": "Intel Corporation",
    # Raspberry Pi
    "B8:27:EB": "Raspberry Pi Foundation",
    "DC:A6:32": "Raspberry Pi Trading Ltd",
    "E4:5F:01": "Raspberry Pi Trading Ltd",
    "28:CD:C1": "Raspberry Pi Trading Ltd",
    # Espressif (IoT, ESP8266, ESP32)
    "18:FE:34": "Espressif Inc.",
    "24:0A:C4": "Espressif Inc.",
    "30:AE:A4": "Espressif Inc.",
    "84:CC:A8": "Espressif Inc.",
    "A4:CF:12": "Espressif Inc.",
    "EC:FA:BC": "Espressif Inc.",
    # Microsoft
    "00:03:FF": "Microsoft Corporation",
    "00:0D:3A": "Microsoft Corporation",
    "00:15:5D": "Microsoft Corporation (Hyper-V)",
    "00:1D:D8": "Microsoft Corporation",
    "00:50:F2": "Microsoft Corporation",
    "70:1C:E7": "Microsoft Corporation",
    # VMware
    "00:05:69": "VMware, Inc.",
    "00:0C:29": "VMware, Inc.",
    "00:1C:14": "VMware, Inc.",
    "00:50:56": "VMware, Inc.",
    # Google
    "00:1A:11": "Google, Inc.",
    "3C:5A:B4": "Google, Inc.",
    "54:60:09": "Google, Inc.",
    "F4:F5:DB": "Google, Inc.",
    # Amazon
    "00:FC:8B": "Amazon Technologies Inc.",
    "44:65:0D": "Amazon Technologies Inc.",
    "68:37:E9": "Amazon Technologies Inc.",
    "74:C2:46": "Amazon Technologies Inc.",
    "AC:63:BE": "Amazon Technologies Inc.",
    # Dell
    "00:14:22": "Dell Inc.",
    "00:18:8B": "Dell Inc.",
    "14:18:77": "Dell Inc.",
    "18:66:DA": "Dell Inc.",
    # HP
    "00:08:02": "Hewlett-Packard",
    "00:0E:7F": "Hewlett-Packard",
    "00:1F:29": "Hewlett-Packard",
    "3C:D9:2B": "Hewlett Packard Enterprise",
    # Samsung
    "00:07:AB": "Samsung Electronics Co.,Ltd",
    "00:12:FB": "Samsung Electronics Co.,Ltd",
    "00:1E:E2": "Samsung Electronics Co.,Ltd",
    "50:85:69": "Samsung Electronics Co.,Ltd",
    # Huawei
    "00:1E:10": "Huawei Technologies Co., Ltd",
    "00:25:9E": "Huawei Technologies Co., Ltd",
    "08:19:A6": "Huawei Technologies Co., Ltd",
    # Ubiquiti
    "00:15:6D": "Ubiquiti Networks Inc.",
    "00:27:22": "Ubiquiti Networks Inc.",
    "24:A4:3C": "Ubiquiti Networks Inc.",
    "B4:FB:E4": "Ubiquiti Networks Inc.",
    # TP-Link
    "00:27:19": "TP-Link Technologies Co.,Ltd",
    "50:3E:AA": "TP-Link Technologies Co.,Ltd",
    "EC:08:6B": "TP-Link Technologies Co.,Ltd",
    # Netgear
    "00:09:5B": "NETGEAR",
    "00:14:6C": "NETGEAR",
    "20:E5:2A": "NETGEAR",
    # ASUS
    "00:1B:FC": "ASUSTek Computer Inc.",
    "04:D9:F5": "ASUSTek Computer Inc.",
    # Sony
    "00:01:4A": "Sony Corporation",
    "00:13:15": "Sony Interactive Entertainment Inc.",
    # Realtek
    "00:E0:4C": "Realtek Semiconductor Corp.",
    "52:54:00": "QEMU / KVM Virtual NIC",
    # Broadcom
    "00:10:18": "Broadcom Corporation",
}

MAC_PATTERN = re.compile(
    r"^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$|"
    r"^([0-9A-Fa-f]{4}\.){2}([0-9A-Fa-f]{4})$|"
    r"^[0-9A-Fa-f]{12}$"
)


@dataclass
class MacReconResult:
    raw_mac: str
    is_valid: bool = False
    normalized: Optional[str] = None
    hyphen_format: Optional[str] = None
    cisco_format: Optional[str] = None
    oui: Optional[str] = None
    vendor: Optional[str] = None
    transmission_type: Optional[str] = None  # Unicast vs Multicast
    administration_type: Optional[str] = None  # Universally Administered vs Locally Administered (randomized)
    is_randomized: bool = False
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_mac": self.raw_mac,
            "is_valid": self.is_valid,
            "normalized": self.normalized,
            "hyphen_format": self.hyphen_format,
            "cisco_format": self.cisco_format,
            "oui": self.oui,
            "vendor": self.vendor,
            "transmission_type": self.transmission_type,
            "administration_type": self.administration_type,
            "is_randomized": self.is_randomized,
            "details": self.details,
            "error": self.error,
        }


class MacRecon:
    """Performs MAC address normalization, OUI vendor lookup, and interface analysis."""

    @staticmethod
    def is_valid_mac(mac: str) -> bool:
        """Checks if a string is a valid MAC address in standard notations."""
        if not mac or not isinstance(mac, str):
            return False
        clean = mac.strip()
        return bool(MAC_PATTERN.match(clean))

    @staticmethod
    def clean_hex(mac: str) -> Optional[str]:
        """Strips separators and returns 12-char uppercase hex string."""
        cleaned = re.sub(r"[^0-9A-Fa-f]", "", mac.strip())
        if len(cleaned) == 12:
            return cleaned.upper()
        return None

    def scan(self, mac_str: str) -> MacReconResult:
        """Analyzes a MAC address."""
        res = MacReconResult(raw_mac=mac_str)
        if not self.is_valid_mac(mac_str):
            res.error = f"Invalid MAC address format: '{mac_str}'"
            return res

        hex12 = self.clean_hex(mac_str)
        if not hex12:
            res.error = f"Could not parse hex characters from '{mac_str}'"
            return res

        res.is_valid = True
        # Formats
        pairs = [hex12[i:i + 2] for i in range(0, 12, 2)]
        res.normalized = ":".join(pairs)
        res.hyphen_format = "-".join(pairs)
        res.cisco_format = f"{hex12[0:4].lower()}.{hex12[4:8].lower()}.{hex12[8:12].lower()}"

        # OUI
        oui_prefix = ":".join(pairs[:3])
        res.oui = oui_prefix
        res.vendor = OUI_DATABASE.get(oui_prefix, "Unknown / Unregistered Vendor")

        # Bitwise flags from first octet
        first_byte = int(pairs[0], 16)
        # Bit 0 (least significant bit): 0 = Unicast, 1 = Multicast
        is_multicast = bool(first_byte & 0x01)
        res.transmission_type = "Multicast" if is_multicast else "Unicast"

        # Bit 1: 0 = Universally Administered (OUI enforced), 1 = Locally Administered (randomized / virtual)
        is_local = bool(first_byte & 0x02)
        res.is_randomized = is_local
        if is_local:
            res.administration_type = "Locally Administered (Private / Randomized MAC)"
            if res.vendor.startswith("Unknown"):
                res.vendor = "Locally Administered / Privacy MAC (iOS/Android/Windows Randomization)"
        else:
            res.administration_type = "Universally Administered (IEEE OUI Enforced)"

        res.details = {
            "first_octet_hex": pairs[0],
            "first_octet_binary": f"{first_byte:08b}",
            "is_multicast": is_multicast,
            "is_locally_administered": is_local,
            "nic_identifier": ":".join(pairs[3:]),
        }

        return res
