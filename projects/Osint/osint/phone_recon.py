"""
Phone number intelligence and carrier/geocoding analysis module.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

try:
    import phonenumbers
    from phonenumbers import carrier, geocoder, timezone
    HAS_PHONENUMBERS = True
except ImportError:
    HAS_PHONENUMBERS = False

NUMBER_TYPE_NAMES = {
    0: "FIXED_LINE",
    1: "MOBILE",
    2: "FIXED_LINE_OR_MOBILE",
    3: "TOLL_FREE",
    4: "PREMIUM_RATE",
    5: "SHARED_COST",
    6: "VOIP",
    7: "PERSONAL_NUMBER",
    8: "PAGER",
    9: "UAN",
    10: "VOICEMAIL",
    -1: "UNKNOWN",
}


@dataclass
class PhoneReconResult:
    raw_number: str
    is_valid: bool = False
    is_possible: bool = False
    country_code: Optional[int] = None
    national_number: Optional[int] = None
    e164_format: Optional[str] = None
    international_format: Optional[str] = None
    national_format: Optional[str] = None
    rfc3966_format: Optional[str] = None
    number_type: Optional[str] = None
    location: Optional[str] = None
    carrier: Optional[str] = None
    timezones: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_number": self.raw_number,
            "is_valid": self.is_valid,
            "is_possible": self.is_possible,
            "country_code": self.country_code,
            "national_number": self.national_number,
            "e164_format": self.e164_format,
            "international_format": self.international_format,
            "national_format": self.national_format,
            "rfc3966_format": self.rfc3966_format,
            "number_type": self.number_type,
            "location": self.location,
            "carrier": self.carrier,
            "timezones": self.timezones,
            "error": self.error,
        }


class PhoneRecon:
    """Performs phone number analysis, formatting, geocoding, carrier, and timezone lookup."""

    def __init__(self, default_region: Optional[str] = None):
        self.default_region = default_region

    def scan(self, number_str: str) -> PhoneReconResult:
        result = PhoneReconResult(raw_number=number_str)
        if not HAS_PHONENUMBERS:
            result.error = "phonenumbers library is not installed"
            return result

        try:
            parsed = phonenumbers.parse(number_str, self.default_region)
            result.is_possible = phonenumbers.is_possible_number(parsed)
            result.is_valid = phonenumbers.is_valid_number(parsed)
            result.country_code = parsed.country_code
            result.national_number = parsed.national_number

            if result.is_possible:
                fmt = phonenumbers.PhoneNumberFormat
                result.e164_format = phonenumbers.format_number(parsed, fmt.E164)
                result.international_format = phonenumbers.format_number(parsed, fmt.INTERNATIONAL)
                result.national_format = phonenumbers.format_number(parsed, fmt.NATIONAL)
                result.rfc3966_format = phonenumbers.format_number(parsed, fmt.RFC3966)

                type_code = phonenumbers.number_type(parsed)
                result.number_type = NUMBER_TYPE_NAMES.get(type_code, "UNKNOWN")

                geo = geocoder.description_for_number(parsed, "en")
                result.location = geo if geo else None

                car = carrier.name_for_number(parsed, "en")
                result.carrier = car if car else None

                tz_list = timezone.time_zones_for_number(parsed)
                result.timezones = list(tz_list) if tz_list else []

        except phonenumbers.NumberParseException as e:
            result.error = f"Parse Error: {e}"
        except Exception as e:
            result.error = str(e)

        return result
