"""
IP address, reverse DNS, port scanning, and network reconnaissance.
Includes cloud provider detection, geolocation resolution, and CIDR subnet intelligence.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
import ipaddress
import json
import socket
from typing import Any, Dict, List, Optional, Union
import urllib.request

COMMON_PORTS = {
    21: "FTP",
    22: "SSH",
    23: "Telnet",
    25: "SMTP",
    53: "DNS",
    80: "HTTP",
    110: "POP3",
    143: "IMAP",
    443: "HTTPS",
    465: "SMTPS",
    587: "Submission",
    993: "IMAPS",
    995: "POP3S",
    1433: "MSSQL",
    1521: "Oracle",
    3306: "MySQL",
    3389: "RDP",
    5432: "PostgreSQL",
    6379: "Redis",
    8080: "HTTP-Proxy",
    8443: "HTTPS-Alt",
    27017: "MongoDB",
}

# Known Cloud and CDN Provider ASNs or keyword signatures
CLOUD_PROVIDERS = [
    ("Cloudflare", ["cloudflare", "13335"]),
    ("Amazon Web Services (AWS)", ["amazon", "aws", "16509", "14618"]),
    ("Google Cloud Platform (GCP)", ["google", "15169", "396982"]),
    ("Microsoft Azure", ["microsoft", "azure", "8075"]),
    ("DigitalOcean", ["digitalocean", "14061"]),
    ("Akamai", ["akamai", "20940", "16625"]),
    ("Fastly", ["fastly", "54113"]),
    ("Hetzner Online", ["hetzner", "24940"]),
    ("Linode / Akamai", ["linode", "63949"]),
    ("Oracle Cloud", ["oracle", "31898"]),
]


@dataclass
class OpenPortInfo:
    port: int
    service: str
    banner: Optional[str] = None


@dataclass
class SubnetInfo:
    network_address: str
    broadcast_address: str
    netmask: str
    total_addresses: int
    usable_hosts: int
    first_host: str
    last_host: str


@dataclass
class IpReconResult:
    ip: str
    version: int
    is_private: bool
    is_loopback: bool
    is_global: bool
    hostname: Optional[str] = None
    aliases: List[str] = field(default_factory=list)
    open_ports: List[OpenPortInfo] = field(default_factory=list)
    asn_info: Dict[str, Any] = field(default_factory=dict)
    geolocation: Dict[str, Any] = field(default_factory=dict)
    cloud_provider: Optional[str] = None
    subnet_info: Optional[SubnetInfo] = None
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ip": self.ip,
            "version": self.version,
            "is_private": self.is_private,
            "is_loopback": self.is_loopback,
            "is_global": self.is_global,
            "hostname": self.hostname,
            "aliases": self.aliases,
            "open_ports": [
                {"port": p.port, "service": p.service, "banner": p.banner}
                for p in self.open_ports
            ],
            "asn_info": self.asn_info,
            "geolocation": self.geolocation,
            "cloud_provider": self.cloud_provider,
            "subnet_info": {
                "network_address": self.subnet_info.network_address,
                "broadcast_address": self.subnet_info.broadcast_address,
                "netmask": self.subnet_info.netmask,
                "total_addresses": self.subnet_info.total_addresses,
                "usable_hosts": self.subnet_info.usable_hosts,
                "first_host": self.subnet_info.first_host,
                "last_host": self.subnet_info.last_host,
            } if self.subnet_info else None,
            "errors": self.errors,
        }


class IpRecon:
    """Performs IP intelligence, reverse DNS resolution, and TCP port scanning."""

    def __init__(self, timeout: float = 1.0, max_threads: int = 20):
        self.timeout = timeout
        self.max_threads = max_threads

    def reverse_dns(self, ip: str) -> tuple[Optional[str], List[str]]:
        """Resolves PTR records / hostname for an IP address."""
        try:
            hostname, aliases, _ = socket.gethostbyaddr(ip)
            return hostname, aliases
        except (socket.herror, socket.gaierror, Exception):
            return None, []

    def scan_port(self, ip: str, port: int, service: str) -> Optional[OpenPortInfo]:
        """Probes a single TCP port and grabs banner if open."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(self.timeout)
                result = s.connect_ex((ip, port))
                if result == 0:
                    banner = None
                    try:
                        # Attempt lightweight banner grab
                        if port in (80, 8080):
                            s.sendall(b"HEAD / HTTP/1.0\r\nHost: " + ip.encode() + b"\r\n\r\n")
                        else:
                            s.sendall(b"\r\n")
                        data = s.recv(256)
                        if data:
                            banner = data.decode("utf-8", errors="ignore").strip().splitlines()[0][:100]
                    except Exception:
                        pass
                    return OpenPortInfo(port=port, service=service, banner=banner)
        except Exception:
            pass
        return None

    def scan_ports(
        self,
        ip: str,
        ports: Optional[Union[Dict[int, str], List[int]]] = None
    ) -> List[OpenPortInfo]:
        """Scans a set of common or custom ports concurrently."""
        if ports is None:
            target_ports = COMMON_PORTS
        elif isinstance(ports, list):
            target_ports = {p: COMMON_PORTS.get(p, f"Port-{p}") for p in ports}
        else:
            target_ports = ports

        open_ports: List[OpenPortInfo] = []

        with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
            future_to_port = {
                executor.submit(self.scan_port, ip, port, service): port
                for port, service in target_ports.items()
            }
            for future in as_completed(future_to_port):
                res = future.result()
                if res:
                    open_ports.append(res)

        open_ports.sort(key=lambda p: p.port)
        return open_ports

    def lookup_asn(self, ip: str) -> Dict[str, Any]:
        """Queries ASN and RDAP data for public IP addresses."""
        asn_data: Dict[str, Any] = {}
        # Try ipwhois if available
        try:
            from ipwhois import IPWhois
            obj = IPWhois(ip)
            res = obj.lookup_rdap(depth=1)
            asn_data = {
                "asn": res.get("asn"),
                "asn_cidr": res.get("asn_cidr"),
                "asn_country_code": res.get("asn_country_code"),
                "asn_description": res.get("asn_description"),
                "asn_registry": res.get("asn_registry"),
                "network_name": res.get("network", {}).get("name") if res.get("network") else None,
            }
            return asn_data
        except Exception:
            pass

        # Fallback to RDAP API
        try:
            rdap_url = f"https://rdap.arin.net/registry/ip/{ip}"
            req = urllib.request.Request(
                rdap_url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0",
                    "Accept": "application/rdap+json",
                }
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    asn_data["network_name"] = payload.get("name")
                    asn_data["handle"] = payload.get("handle")
                    asn_data["asn_cidr"] = f"{payload.get('startAddress')} - {payload.get('endAddress')}"
        except Exception as e:
            asn_data["error"] = str(e)

        return asn_data

    def lookup_geolocation(self, ip: str) -> Dict[str, Any]:
        """Resolves geographical location for global IP address."""
        geo: Dict[str, Any] = {}
        try:
            fields = "status,message,country,countryCode,region,regionName,city,zip,lat,lon,timezone,isp,org,as"
            url = f"http://ip-api.com/json/{ip}?fields={fields}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINT-Toolkit/1.0"}
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    if data.get("status") == "success":
                        geo = {
                            "country": data.get("country"),
                            "country_code": data.get("countryCode"),
                            "region": data.get("regionName"),
                            "city": data.get("city"),
                            "postal_code": data.get("zip"),
                            "latitude": data.get("lat"),
                            "longitude": data.get("lon"),
                            "timezone": data.get("timezone"),
                            "isp": data.get("isp"),
                            "organization": data.get("org"),
                            "as_number": data.get("as"),
                        }
        except Exception:
            pass

        return geo

    def detect_cloud_provider(
        self,
        asn_info: Dict[str, Any],
        hostname: Optional[str] = None,
        geo_info: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """Identifies major cloud, hosting, or CDN infrastructure."""
        combined_text = " ".join([
            str(asn_info.get("asn_description", "")),
            str(asn_info.get("network_name", "")),
            str(asn_info.get("asn", "")),
            str(hostname or ""),
            str((geo_info or {}).get("isp", "")),
            str((geo_info or {}).get("organization", "")),
            str((geo_info or {}).get("as_number", "")),
        ]).lower()

        for provider_name, keywords in CLOUD_PROVIDERS:
            if any(kw.lower() in combined_text for kw in keywords):
                return provider_name
        return None

    @staticmethod
    def analyze_cidr(cidr_str: str) -> Optional[SubnetInfo]:
        """Calculates network range, broadcast, netmask, and hosts for CIDR block."""
        try:
            net = ipaddress.ip_network(cidr_str.strip(), strict=False)
            hosts = list(net.hosts()) if net.num_addresses <= 1024 else []
            first_host = str(hosts[0]) if hosts else str(net.network_address)
            last_host = str(hosts[-1]) if hosts else str(net.broadcast_address)
            usable = max(0, net.num_addresses - 2) if net.version == 4 else net.num_addresses

            return SubnetInfo(
                network_address=str(net.network_address),
                broadcast_address=str(net.broadcast_address) if net.version == 4 else "N/A",
                netmask=str(net.netmask),
                total_addresses=net.num_addresses,
                usable_hosts=usable,
                first_host=first_host,
                last_host=last_host,
            )
        except Exception:
            return None

    def scan(
        self,
        ip_str: str,
        scan_ports: bool = True,
        lookup_whois: bool = True,
        ports: Optional[Union[Dict[int, str], List[int]]] = None
    ) -> IpReconResult:
        """Runs the IP reconnaissance pipeline."""
        clean_ip = ip_str.strip()

        # CIDR detection
        subnet = None
        if "/" in clean_ip:
            subnet = self.analyze_cidr(clean_ip)
            net_obj = ipaddress.ip_network(clean_ip, strict=False)
            ip_obj = net_obj.network_address
            clean_ip = str(ip_obj)
        else:
            ip_obj = ipaddress.ip_address(clean_ip)

        hostname, aliases = self.reverse_dns(clean_ip)

        open_ports: List[OpenPortInfo] = []
        if scan_ports:
            open_ports = self.scan_ports(clean_ip, ports=ports)

        asn_info: Dict[str, Any] = {}
        geo_info: Dict[str, Any] = {}
        if lookup_whois and ip_obj.is_global:
            asn_info = self.lookup_asn(clean_ip)
            geo_info = self.lookup_geolocation(clean_ip)

        cloud_prov = self.detect_cloud_provider(asn_info, hostname=hostname, geo_info=geo_info)

        return IpReconResult(
            ip=clean_ip,
            version=ip_obj.version,
            is_private=ip_obj.is_private,
            is_loopback=ip_obj.is_loopback,
            is_global=ip_obj.is_global,
            hostname=hostname,
            aliases=aliases,
            open_ports=open_ports,
            asn_info=asn_info,
            geolocation=geo_info,
            cloud_provider=cloud_prov,
            subnet_info=subnet,
        )
