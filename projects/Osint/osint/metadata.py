"""
File metadata, EXIF, GPS location extraction, Office metadata, and leaked secret scanning.
"""

from dataclasses import dataclass, field
import hashlib
import mimetypes
import os
import re
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET
import zipfile


@dataclass
class GpsCoordinates:
    latitude: float
    longitude: float
    altitude: Optional[float] = None
    maps_url: str = ""
    osm_url: str = ""


@dataclass
class SecretFinding:
    secret_type: str
    line_number: int
    masked_value: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.secret_type,
            "line": self.line_number,
            "snippet": self.masked_value,
        }


@dataclass
class FileMetadataResult:
    file_path: str
    file_name: str
    file_size_bytes: int
    mime_type: Optional[str] = None
    md5: str = ""
    sha1: str = ""
    sha256: str = ""
    is_image: bool = False
    is_pdf: bool = False
    is_office: bool = False
    exif_data: Dict[str, Any] = field(default_factory=dict)
    gps: Optional[GpsCoordinates] = None
    pdf_metadata: Dict[str, Any] = field(default_factory=dict)
    office_metadata: Dict[str, Any] = field(default_factory=dict)
    secrets_detected: List[Dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "file_name": self.file_name,
            "file_size_bytes": self.file_size_bytes,
            "mime_type": self.mime_type,
            "md5": self.md5,
            "sha1": self.sha1,
            "sha256": self.sha256,
            "is_image": self.is_image,
            "is_pdf": self.is_pdf,
            "is_office": self.is_office,
            "exif_data": self.exif_data,
            "gps": {
                "latitude": self.gps.latitude,
                "longitude": self.gps.longitude,
                "altitude": self.gps.altitude,
                "maps_url": self.gps.maps_url,
                "osm_url": self.gps.osm_url,
            } if self.gps else None,
            "pdf_metadata": self.pdf_metadata,
            "office_metadata": self.office_metadata,
            "secrets_detected": self.secrets_detected,
            "errors": self.errors,
        }


# High-confidence secret signatures for code / text file intelligence
SECRET_PATTERNS = [
    ("AWS Access Key ID", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    ("GitHub Personal Access Token", re.compile(r"\b(ghp_[0-9a-zA-Z]{36}|github_pat_[0-9a-zA-Z_]{60,90})\b")),
    ("Google API Key", re.compile(r"\b(AIza[0-9A-Za-z\-_]{35})\b")),
    ("OpenAI API Key", re.compile(r"\b(sk-[a-zA-Z0-9]{48}|sk-proj-[a-zA-Z0-9_-]{48,})\b")),
    ("Anthropic API Key", re.compile(r"\b(sk-ant-[a-zA-Z0-9_-]{32,})\b")),
    ("Hugging Face Token", re.compile(r"\b(hf_[a-zA-Z0-9]{34,})\b")),
    ("Slack Webhook URL", re.compile(
        r"(https://hooks\.slack\.com/services/T[a-zA-Z0-9_]+/B[a-zA-Z0-9_]+/[a-zA-Z0-9_]+)"
    )),
    ("Stripe API Key", re.compile(r"\b((?:sk|pk)_(?:live|test)_[0-9a-zA-Z]{24,34})\b")),
    ("Private RSA / SSH Key", re.compile(r"(-----BEGIN (?:RSA |OPENSSH |EC |PGP )?PRIVATE KEY-----)")),
    ("JWT Token", re.compile(r"\b(eyJ[a-zA-Z0-9_-]{10,}\.eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,})\b")),
]


class MetadataRecon:
    """Analyzes files for metadata, cryptographic fingerprints, EXIF data, and GPS tags."""

    @staticmethod
    def calculate_hashes(file_path: str) -> tuple[str, str, str]:
        """Calculates MD5, SHA1, and SHA256 of the given file."""
        md5 = hashlib.md5()
        sha1 = hashlib.sha1()
        sha256 = hashlib.sha256()

        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                md5.update(chunk)
                sha1.update(chunk)
                sha256.update(chunk)

        return md5.hexdigest(), sha1.hexdigest(), sha256.hexdigest()

    @staticmethod
    def _convert_dms_to_dd(dms_values: Any, ref: str) -> Optional[float]:
        """Converts Degrees Minutes Seconds rational tuples to decimal degrees."""
        try:
            def to_float(val: Any) -> float:
                if hasattr(val, "num") and hasattr(val, "den"):
                    return float(val.num) / float(val.den)
                if isinstance(val, (int, float)):
                    return float(val)
                if isinstance(val, tuple) and len(val) == 2:
                    return float(val[0]) / float(val[1])
                return float(val)

            deg = to_float(dms_values[0])
            minutes = to_float(dms_values[1])
            seconds = to_float(dms_values[2])

            dd = deg + (minutes / 60.0) + (seconds / 3600.0)
            if ref.upper() in ["S", "W"]:
                dd = -dd
            return round(dd, 6)
        except Exception:
            return None

    def extract_exif(self, file_path: str) -> tuple[Dict[str, Any], Optional[GpsCoordinates]]:
        """Extracts EXIF metadata and GPS coordinates from image files."""
        exif_dict: Dict[str, Any] = {}
        gps_coords: Optional[GpsCoordinates] = None

        try:
            import exifread
            with open(file_path, "rb") as f:
                tags = exifread.process_file(f, details=False)

            interesting_tags = [
                "Image Make", "Image Model", "Image Software", "Image DateTime",
                "EXIF DateTimeOriginal", "EXIF LensModel", "EXIF ExposureTime",
                "EXIF FNumber", "EXIF ISOSpeedRatings", "EXIF FocalLength",
            ]
            for tag in interesting_tags:
                if tag in tags:
                    clean_name = tag.split(" ", 1)[-1]
                    exif_dict[clean_name] = str(tags[tag])

            # GPS parsing
            if "GPS GPSLatitude" in tags and "GPS GPSLongitude" in tags:
                lat_ref = str(tags.get("GPS GPSLatitudeRef", "N"))
                lon_ref = str(tags.get("GPS GPSLongitudeRef", "E"))
                lat_vals = tags["GPS GPSLatitude"].values
                lon_vals = tags["GPS GPSLongitude"].values

                lat = self._convert_dms_to_dd(lat_vals, lat_ref)
                lon = self._convert_dms_to_dd(lon_vals, lon_ref)

                if lat is not None and lon is not None:
                    alt = None
                    if "GPS GPSAltitude" in tags:
                        alt_val = tags["GPS GPSAltitude"].values[0]
                        if hasattr(alt_val, "num") and hasattr(alt_val, "den"):
                            alt = round(float(alt_val.num) / float(alt_val.den), 2)

                    maps_url = f"https://www.google.com/maps?q={lat},{lon}"
                    osm_url = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=16/{lat}/{lon}"

                    gps_coords = GpsCoordinates(
                        latitude=lat,
                        longitude=lon,
                        altitude=alt,
                        maps_url=maps_url,
                        osm_url=osm_url
                    )

        except Exception as e:
            exif_dict["error"] = str(e)

        return exif_dict, gps_coords

    def extract_pdf_metadata(self, file_path: str) -> Dict[str, Any]:
        """Extracts metadata from PDF documents."""
        metadata: Dict[str, Any] = {}
        try:
            import pypdf
            reader = pypdf.PdfReader(file_path)
            meta = reader.metadata
            if meta:
                for k, v in meta.items():
                    key = k.lstrip("/")
                    metadata[key] = str(v)
            metadata["pages"] = len(reader.pages)
        except Exception as e:
            metadata["error"] = str(e)

        return metadata

    def extract_office_metadata(self, file_path: str) -> Dict[str, Any]:
        """Extracts author, created date, and editor data from OOXML Office docs (.docx, .xlsx, .pptx)."""
        metadata: Dict[str, Any] = {}
        try:
            if zipfile.is_zipfile(file_path):
                with zipfile.ZipFile(file_path, "r") as zf:
                    if "docProps/core.xml" in zf.namelist():
                        core_xml = zf.read("docProps/core.xml")
                        root = ET.fromstring(core_xml)
                        for elem in root:
                            tag_name = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
                            if elem.text:
                                metadata[tag_name] = elem.text.strip()
        except Exception as e:
            metadata["error"] = str(e)

        return metadata

    def scan_for_secrets(self, file_path: str, max_size_bytes: int = 2 * 1024 * 1024) -> List[Dict[str, Any]]:
        """Scans text/code files for leaked credentials and tokens."""
        findings: List[Dict[str, Any]] = []
        try:
            if os.path.getsize(file_path) > max_size_bytes:
                return findings

            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                for line_no, line in enumerate(f, start=1):
                    for sec_type, pattern in SECRET_PATTERNS:
                        match = pattern.search(line)
                        if match:
                            raw_val = match.group(1)
                            # Mask secret snippet
                            if len(raw_val) > 8:
                                masked = f"{raw_val[:4]}...{raw_val[-4:]}"
                            else:
                                masked = "****"
                            findings.append({
                                "type": sec_type,
                                "line": line_no,
                                "snippet": masked,
                            })
        except Exception:
            pass

        return findings

    def scan(self, file_path: str) -> FileMetadataResult:
        """Analyzes a file and extracts all available metadata."""
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            res = FileMetadataResult(
                file_path=file_path,
                file_name=os.path.basename(file_path),
                file_size_bytes=0,
            )
            res.errors.append("File not found")
            return res

        file_name = os.path.basename(abs_path)
        file_size = os.path.getsize(abs_path)
        mime_type, _ = mimetypes.guess_type(abs_path)

        md5, sha1, sha256 = self.calculate_hashes(abs_path)

        is_image = bool(mime_type and mime_type.startswith("image/")) or abs_path.lower().endswith(
            (".jpg", ".jpeg", ".png", ".tiff", ".webp")
        )
        is_pdf = bool(mime_type == "application/pdf") or abs_path.lower().endswith(".pdf")
        is_office = abs_path.lower().endswith((".docx", ".xlsx", ".pptx", ".odt", ".ods"))

        exif_data, gps = {}, None
        if is_image:
            exif_data, gps = self.extract_exif(abs_path)

        pdf_metadata = {}
        if is_pdf:
            pdf_metadata = self.extract_pdf_metadata(abs_path)

        office_metadata = {}
        if is_office:
            office_metadata = self.extract_office_metadata(abs_path)

        # Scan for leaked credentials if text or code or small file
        secrets = []
        is_text_or_code = bool(
            (mime_type and (mime_type.startswith("text/") or "json" in mime_type or "xml" in mime_type))
            or abs_path.lower().endswith(
                (".txt", ".md", ".py", ".js", ".ts", ".html", ".env", ".cfg", ".ini", ".json", ".yaml", ".yml", ".sh")
            )
        )
        if is_text_or_code and file_size <= 2 * 1024 * 1024:
            secrets = self.scan_for_secrets(abs_path)

        return FileMetadataResult(
            file_path=abs_path,
            file_name=file_name,
            file_size_bytes=file_size,
            mime_type=mime_type,
            md5=md5,
            sha1=sha1,
            sha256=sha256,
            is_image=is_image,
            is_pdf=is_pdf,
            is_office=is_office,
            exif_data=exif_data,
            gps=gps,
            pdf_metadata=pdf_metadata,
            office_metadata=office_metadata,
            secrets_detected=secrets,
        )
