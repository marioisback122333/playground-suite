"""
Tests for MacRecon module.
"""

from osint.mac_recon import MacRecon, MacReconResult


def test_mac_valid_formats():
    recon = MacRecon()

    # Standard colon notation
    res = recon.scan("00:03:93:1A:2B:3C")
    assert res.is_valid is True
    assert res.normalized == "00:03:93:1A:2B:3C"
    assert res.hyphen_format == "00-03-93-1A-2B-3C"
    assert res.cisco_format == "0003.931a.2b3c"
    assert res.oui == "00:03:93"
    assert "Apple" in res.vendor

    # Hyphen notation
    res_hyphen = recon.scan("00-03-93-1A-2B-3C")
    assert res_hyphen.is_valid is True
    assert res_hyphen.normalized == "00:03:93:1A:2B:3C"

    # Cisco dot notation
    res_cisco = recon.scan("0003.931a.2b3c")
    assert res_cisco.is_valid is True
    assert res_cisco.normalized == "00:03:93:1A:2B:3C"

    # Bare 12 hex characters
    res_bare = recon.scan("0003931A2B3C")
    assert res_bare.is_valid is True
    assert res_bare.normalized == "00:03:93:1A:2B:3C"


def test_mac_oui_database_lookups():
    recon = MacRecon()

    # Cisco
    res_cisco = recon.scan("00:00:0C:4A:1F:22")
    assert "Cisco" in res_cisco.vendor

    # Raspberry Pi
    res_rpi = recon.scan("B8:27:EB:01:02:03")
    assert "Raspberry Pi" in res_rpi.vendor

    # VMware
    res_vmware = recon.scan("00:50:56:12:34:56")
    assert "VMware" in res_vmware.vendor

    # Unknown vendor
    res_unknown = recon.scan("00:99:88:77:66:55")
    assert "Unknown" in res_unknown.vendor


def test_mac_transmission_and_randomization():
    recon = MacRecon()

    # Unicast & Universally administered (bit 0 = 0, bit 1 = 0 in first byte)
    # 0x00 -> 00000000
    res_uni = recon.scan("00:1A:2B:3C:4D:5E")
    assert res_uni.transmission_type == "Unicast"
    assert res_uni.is_randomized is False
    assert "Universally Administered" in res_uni.administration_type

    # Multicast (bit 0 = 1 in first byte, e.g. 01:00:5E)
    res_multi = recon.scan("01:00:5E:00:00:01")
    assert res_multi.transmission_type == "Multicast"

    # Locally administered / randomized (bit 1 = 1 in first byte, e.g. DA:A1:19)
    # 0xDA = 11011010 -> bit 1 is 1
    res_local = recon.scan("DA:A1:19:00:11:22")
    assert res_local.is_randomized is True
    assert "Locally Administered" in res_local.administration_type


def test_mac_invalid_inputs():
    recon = MacRecon()

    assert recon.scan("").is_valid is False
    assert recon.scan("not-a-mac").is_valid is False
    assert recon.scan("00:11:22:33:44").is_valid is False  # too short
    assert recon.scan("00:11:22:33:44:55:66").is_valid is False  # too long
    assert recon.scan("GG:HH:II:JJ:KK:LL").is_valid is False  # non-hex


def test_mac_to_dict():
    res = MacReconResult(
        raw_mac="00:1A:2B:3C:4D:5E",
        is_valid=True,
        normalized="00:1A:2B:3C:4D:5E",
        vendor="Google, Inc.",
        transmission_type="Unicast",
    )
    d = res.to_dict()
    assert d["raw_mac"] == "00:1A:2B:3C:4D:5E"
    assert d["is_valid"] is True
    assert d["vendor"] == "Google, Inc."
