"""
Tests for PhoneRecon module.
"""

from osint.phone_recon import PhoneRecon, PhoneReconResult


def test_phone_recon_valid_number():
    recon = PhoneRecon()
    # Google Mountain View HQ number
    res = recon.scan("+16502530000")
    assert res.is_valid is True
    assert res.is_possible is True
    assert res.country_code == 1
    assert res.e164_format == "+16502530000"
    assert "650" in res.national_format
    assert res.location is not None
    assert "CA" in res.location or "California" in res.location or "Mountain View" in res.location
    assert len(res.timezones) > 0
    assert "America/Los_Angeles" in res.timezones


def test_phone_recon_invalid_number():
    recon = PhoneRecon()
    res = recon.scan("not-a-phone-number-at-all")
    assert res.is_valid is False
    assert res.error is not None or not res.is_possible


def test_phone_recon_result_to_dict():
    res = PhoneReconResult(
        raw_number="+14155552671",
        is_valid=True,
        country_code=1,
        e164_format="+14155552671",
        location="San Francisco, CA",
        carrier="Verizon",
    )
    d = res.to_dict()
    assert d["raw_number"] == "+14155552671"
    assert d["country_code"] == 1
    assert d["location"] == "San Francisco, CA"
    assert d["carrier"] == "Verizon"
