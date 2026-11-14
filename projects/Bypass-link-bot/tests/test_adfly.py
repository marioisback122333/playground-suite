"""Tests for AdFly handler."""

import pytest
import base64
from bypass_link_bot.handlers.adfly import AdFlyHandler


def mock_adfly_ysmm(url: str) -> str:
    """Helper to produce valid ysmm string for testing."""
    padded = "0123456789abcdef" + url + "fedcba9876543210"
    b64 = list(base64.b64encode(padded.encode()).decode())
    
    # Server-side XOR step
    i = 0
    while i < len(b64):
        if b64[i].isdigit():
            for j in range(i + 1, len(b64)):
                if b64[j].isdigit():
                    s = int(b64[i]) ^ int(b64[j])
                    if s < 10:
                        b64[i] = str(s)
                    i = j
                    break
        i += 1
        
    b64_str = "".join(b64)
    n = len(b64_str)
    left_len = (n + 1) // 2
    left = list(b64_str[:left_len])
    right = list(reversed(b64_str[left_len:]))
    ysmm = []
    for i in range(left_len):
        ysmm.append(left[i])
        if i < len(right):
            ysmm.append(right[i])
    return "".join(ysmm)


def test_adfly_can_handle():
    handler = AdFlyHandler()
    assert handler.can_handle("http://adf.ly/12345")
    assert handler.can_handle("https://q.gs/xyz")
    assert handler.can_handle("https://sub.j.gs/abc")
    assert not handler.can_handle("https://google.com/test")


def test_adfly_decode_ysmm():
    target = "https://my-secret-destination.org/file/archive.zip"
    ysmm = mock_adfly_ysmm(target)
    decoded = AdFlyHandler.decode_ysmm(ysmm)
    assert decoded == target


def test_adfly_decode_invalid_ysmm():
    assert AdFlyHandler.decode_ysmm("invalid_string_not_base64") is None
    assert AdFlyHandler.decode_ysmm("") is None
