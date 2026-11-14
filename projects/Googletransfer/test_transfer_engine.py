"""
Unit tests for Google Transfer Engine and BandwidthOptimizer.
"""

import http.server
import socketserver
import threading
from pathlib import Path
import pytest

from transfer_engine import BandwidthOptimizer, LinkType, TransferEngine


def test_detect_link_type_google_drive():
    url1 = "https://drive.google.com/file/d/1a2b3c4d5e6f7g8h9/view?usp=sharing"
    info1 = TransferEngine.detect_link_type(url1)
    assert info1.link_type == LinkType.GOOGLE_DRIVE
    assert info1.identifier == "1a2b3c4d5e6f7g8h9"

    url2 = "https://drive.google.com/open?id=xyz987654321"
    info2 = TransferEngine.detect_link_type(url2)
    assert info2.link_type == LinkType.GOOGLE_DRIVE
    assert info2.identifier == "xyz987654321"

    url3 = "https://drive.google.com/drive/folders/folder_id_12345"
    info3 = TransferEngine.detect_link_type(url3)
    assert info3.link_type == LinkType.GOOGLE_DRIVE
    assert info3.identifier == "folder_id_12345"


def test_detect_link_type_telegram():
    url_public = "https://t.me/tech_channel/1045"
    info_pub = TransferEngine.detect_link_type(url_public)
    assert info_pub.link_type == LinkType.TELEGRAM
    assert info_pub.identifier == "tech_channel/1045"

    url_private = "https://t.me/c/1234567890/567"
    info_priv = TransferEngine.detect_link_type(url_private)
    assert info_priv.link_type == LinkType.TELEGRAM
    assert info_priv.identifier == "1234567890/567"


def test_detect_link_type_direct():
    url = "https://example.com/files/archive_dataset.tar.gz"
    info = TransferEngine.detect_link_type(url)
    assert info.link_type == LinkType.DIRECT
    assert info.suggested_filename == "archive_dataset.tar.gz"


def test_detect_link_type_magnet():
    url = "magnet:?xt=urn:btih:d6b0ab837f48039c394c4fb34e2c2149b04d1"
    info = TransferEngine.detect_link_type(url)
    assert info.link_type == LinkType.MAGNET


def test_detect_link_type_media_stream():
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    info = TransferEngine.detect_link_type(url)
    assert info.link_type == LinkType.MEDIA_STREAM


def test_categorize_file():
    assert TransferEngine.categorize_file("movie.mp4") == "Videos"
    assert TransferEngine.categorize_file("track.flac") == "Audio"
    assert TransferEngine.categorize_file("report.pdf") == "Documents"
    assert TransferEngine.categorize_file("backup.zip") == "Archives"
    assert TransferEngine.categorize_file("installer.exe") == "Software"
    assert TransferEngine.categorize_file("random.xyz") == "Miscellaneous"


def test_sanitize_filename():
    unsafe = 'My:Cool?File*Name<>|/"test.zip'
    cleaned = TransferEngine.sanitize_filename(unsafe)
    assert ":" not in cleaned
    assert "?" not in cleaned
    assert "*" not in cleaned
    assert "<" not in cleaned
    assert ">" not in cleaned
    assert "|" not in cleaned
    assert "/" not in cleaned
    assert '"' not in cleaned
    assert cleaned.endswith("test.zip")


def test_destination_path(tmp_path):
    engine = TransferEngine(base_destination=tmp_path)
    dest = engine.get_destination_path("document.pdf", organize_by_type=True)
    assert dest.parent.name == "Documents"
    assert dest.name == "document.pdf"

    dest_unorganized = engine.get_destination_path("document.pdf", organize_by_type=False)
    assert dest_unorganized.parent == tmp_path
    assert dest_unorganized.name == "document.pdf"


def test_build_colab_commands(tmp_path):
    engine = TransferEngine(base_destination=tmp_path)

    ltype, cmd = engine.build_colab_commands("https://example.com/file.zip", "custom.zip")
    assert ltype == LinkType.DIRECT
    assert "aria2c" in cmd
    assert "-x16" in cmd
    assert 'custom.zip' in cmd

    ltype, cmd = engine.build_colab_commands("https://drive.google.com/file/d/12345/view")
    assert ltype == LinkType.GOOGLE_DRIVE
    assert "gdown --id" in cmd
    assert "12345" in cmd

    ltype, cmd = engine.build_colab_commands("https://www.youtube.com/watch?v=abc")
    assert ltype == LinkType.MEDIA_STREAM
    assert "yt-dlp" in cmd


def test_direct_download(tmp_path):
    test_content = b"Colab transfer dummy content 12345"

    class SimpleHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header('Content-Disposition', 'attachment; filename="server_file.txt"')
            self.end_headers()
            self.wfile.write(test_content)

        def log_message(self, format, *args):
            pass

    server = socketserver.TCPServer(("127.0.0.1", 0), SimpleHandler)
    port = server.server_address[1]

    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True
    server_thread.start()

    try:
        engine = TransferEngine(base_destination=tmp_path)
        downloaded = engine.download_direct(
            f"http://127.0.0.1:{port}/sample",
            organize_by_type=True
        )

        assert downloaded.exists()
        assert downloaded.name == "server_file.txt"
        assert downloaded.read_bytes() == test_content
        assert downloaded.parent.name == "Documents"
    finally:
        server.shutdown()
        server.server_close()


def test_bandwidth_optimizer_aria2_flags():
    flags = BandwidthOptimizer.get_aria2_flags(connections=16, split=16)
    assert "-x16" in flags
    assert "-s16" in flags
    assert "--file-allocation=none" in flags
    assert "--disk-cache=64M" in flags


def test_bandwidth_optimizer_rclone_flags():
    flags = BandwidthOptimizer.get_rclone_flags(chunk_size_mb=128, transfers=8)
    assert "--drive-chunk-size=128M" in flags
    assert "--transfers=8" in flags
    assert "--fast-list" in flags


def test_bandwidth_optimizer_streaming_curl():
    cmd = BandwidthOptimizer.build_streaming_curl_command(
        "https://example.com/bigfile.iso",
        "/content/drive/MyDrive/bigfile.iso"
    )
    assert "curl -L" in cmd
    assert "/content/drive/MyDrive/bigfile.iso" in cmd


def test_bandwidth_optimizer_estimate_duration():
    # 100 MB at 800 Mbps (100 MB/s) takes approx 1.00 second
    one_hundred_mb = 100 * 1_000_000
    duration = BandwidthOptimizer.estimate_transfer_seconds(one_hundred_mb, speed_mbps=800.0)
    assert 0.9 <= duration <= 1.1

    with pytest.raises(ValueError):
        BandwidthOptimizer.estimate_transfer_seconds(1000, speed_mbps=-10)
