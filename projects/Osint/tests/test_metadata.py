"""
Tests for MetadataRecon module.
"""

import hashlib
import os
import tempfile
from osint.metadata import MetadataRecon, GpsCoordinates


def test_calculate_hashes():
    data = b"Hello, OSINT intelligence world!"
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(data)
        path = f.name

    try:
        md5, sha1, sha256 = MetadataRecon.calculate_hashes(path)
        assert md5 == hashlib.md5(data).hexdigest()
        assert sha1 == hashlib.sha1(data).hexdigest()
        assert sha256 == hashlib.sha256(data).hexdigest()
    finally:
        os.remove(path)


def test_convert_dms_to_dd():
    # 37 deg 46 min 29.88 sec North, 122 deg 25 min 9.84 sec West (San Francisco)
    lat_dms = [(37, 1), (46, 1), (2988, 100)]
    lat = MetadataRecon._convert_dms_to_dd(lat_dms, "N")
    assert lat is not None
    assert round(lat, 2) == 37.77

    lon_dms = [(122, 1), (25, 1), (984, 100)]
    lon = MetadataRecon._convert_dms_to_dd(lon_dms, "W")
    assert lon is not None
    assert round(lon, 2) == -122.42


def test_scan_nonexistent_file():
    recon = MetadataRecon()
    res = recon.scan("/non/existent/path/for/sure.txt")
    assert res.file_size_bytes == 0
    assert "File not found" in res.errors


def test_scan_text_file():
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        f.write(b"Intelligence gathering sample")
        path = f.name

    try:
        recon = MetadataRecon()
        res = recon.scan(path)
        assert res.file_name == os.path.basename(path)
        assert res.file_size_bytes == len(b"Intelligence gathering sample")
        assert res.is_image is False
        assert res.is_pdf is False
        assert len(res.md5) == 32
        d = res.to_dict()
        assert d["file_name"] == os.path.basename(path)
    finally:
        os.remove(path)


def test_gps_coordinates_formatting():
    coords = GpsCoordinates(
        latitude=37.7749,
        longitude=-122.4194,
        altitude=15.0,
        maps_url="https://www.google.com/maps?q=37.7749,-122.4194",
        osm_url="https://www.openstreetmap.org/?mlat=37.7749&mlon=-122.4194",
    )
    assert coords.latitude == 37.7749
    assert "google.com" in coords.maps_url
