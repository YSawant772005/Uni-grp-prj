"""Clearly labelled synthetic fee and amenity metadata for the mass demo catalogue.

These values are deliberately fictional. They exist so the local QA catalogue can
display realistic-looking cost/campus information for every generated university
without inventing source evidence or creating one database row per programme.

Every value returned here is marked ``unverified`` and carries a notice. The
real/source-backed catalogue is never affected: helpers return nothing unless an
institution has both ``demo_fixture`` and the ``demo_details`` marker.
"""
from __future__ import annotations

import hashlib
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

DEMO_DETAILS_KEY = "demo_details"
MASS_SLUG_PREFIX = "demo-mass-university-"
DEMO_NOTICE = (
    "Illustrative demo figures and facilities only. Fictional and unverified; "
    "not official prices, accreditation or campus information."
)

AMENITIES = (
    "Central library", "24-hour study spaces", "Student union", "Sports centre",
    "Fitness studio", "Career centre", "International student office",
    "On-campus residences", "Science laboratories", "Design studios",
    "Computer labs", "Campus Wi-Fi", "Health clinic", "Counselling service",
    "Accessible learning support", "Innovation incubator", "Cultural centre",
    "Language centre", "Cafeteria", "Green campus gardens", "Shuttle service",
    "Childcare centre", "Alumni network", "Booking and ticketing office",
    "Wellbeing support", "Prayer and reflection rooms", "Bike hire", "Food hall",
    "Maker space", "Theatre and lecture hall", "Writing centre",
)

CAMPUS_SETTINGS = (
    "City-centre campus", "Residential campus", "Riverside campus",
    "Hillside campus", "Greenfield campus", "Historic quadrangle campus",
    "Waterfront campus", "Science park campus",
)

CURRENCY_BY_COUNTRY = {
    "AF": "AFN", "AL": "ALL", "DZ": "DZD", "AD": "EUR", "AO": "AOA",
    "AG": "XCD", "AR": "ARS", "AM": "AMD", "AU": "AUD", "AT": "EUR",
    "AZ": "AZN", "BS": "BSD", "BH": "BHD", "BD": "BDT", "BB": "BBD",
    "BY": "BYN", "BE": "EUR", "BZ": "BZD", "BJ": "XOF", "BT": "BTN",
    "BO": "BOB", "BA": "BAM", "BW": "BWP", "BR": "BRL", "BN": "BND",
    "BG": "BGN", "BF": "XOF", "BI": "BIF", "CV": "CVE", "KH": "KHR",
    "CM": "XAF", "CA": "CAD", "CF": "XAF", "TD": "XAF", "CL": "CLP",
    "CN": "CNY", "CO": "COP", "KM": "KMF", "CG": "XAF", "CR": "CRC",
    "CI": "XOF", "HR": "EUR", "CU": "CUP", "CY": "EUR", "CZ": "CZK",
    "CD": "CDF", "DK": "DKK", "DJ": "DJF", "DM": "XCD", "DO": "DOP",
    "EC": "USD", "EG": "EGP", "SV": "USD", "GQ": "XAF", "ER": "ERN",
    "EE": "EUR", "SZ": "SZL", "ET": "ETB", "FJ": "FJD", "FI": "EUR",
    "FR": "EUR", "GA": "XAF", "GM": "GMD", "GE": "GEL", "DE": "EUR",
    "GH": "GHS", "GR": "EUR", "GD": "XCD", "GT": "GTQ", "GN": "GNF",
    "GW": "XOF", "GY": "GYD", "HT": "HTG", "VA": "EUR", "HN": "HNL",
    "HU": "HUF", "IS": "ISK", "IN": "INR", "ID": "IDR", "IR": "IRR",
    "IQ": "IQD", "IE": "EUR", "IL": "ILS", "IT": "EUR", "JM": "JMD",
    "JP": "JPY", "JO": "JOD", "KZ": "KZT", "KE": "KES", "KI": "AUD",
    "KW": "KWD", "KG": "KGS", "LA": "LAK", "LV": "EUR", "LB": "LBP",
    "LS": "LSL", "LR": "LRD", "LY": "LYD", "LI": "CHF", "LT": "EUR",
    "LU": "EUR", "MG": "MGA", "MW": "MWK", "MY": "MYR", "MV": "MVR",
    "ML": "XOF", "MT": "EUR", "MH": "USD", "MR": "MRU", "MU": "MUR",
    "MX": "MXN", "FM": "USD", "MD": "MDL", "MC": "EUR", "MN": "MNT",
    "ME": "EUR", "MA": "MAD", "MZ": "MZN", "MM": "MMK", "NA": "NAD",
    "NR": "AUD", "NP": "NPR", "NL": "EUR", "NZ": "NZD", "NI": "NIO",
    "NE": "XOF", "NG": "NGN", "KP": "KPW", "MK": "MKD", "NO": "NOK",
    "OM": "OMR", "PK": "PKR", "PW": "USD", "PS": "ILS", "PA": "PAB",
    "PG": "PGK", "PY": "PYG", "PE": "PEN", "PH": "PHP", "PL": "PLN",
    "PT": "EUR", "QA": "QAR", "RO": "RON", "RU": "RUB", "RW": "RWF",
    "KN": "XCD", "LC": "XCD", "VC": "XCD", "WS": "WST", "SM": "EUR",
    "ST": "STN", "SA": "SAR", "SN": "XOF", "RS": "RSD", "SC": "SCR",
    "SL": "SLL", "SG": "SGD", "SK": "EUR", "SI": "EUR", "SB": "SBD",
    "SO": "SOS", "ZA": "ZAR", "KR": "KRW", "SS": "SSP", "ES": "EUR",
    "LK": "LKR", "SD": "SDG", "SR": "SRD", "SE": "SEK", "CH": "CHF",
    "SY": "SYP", "TJ": "TJS", "TZ": "TZS", "TH": "THB", "TL": "USD",
    "TG": "XOF", "TO": "TOP", "TT": "TTD", "TN": "TND", "TR": "TRY",
    "TM": "TMT", "TV": "AUD", "UG": "UGX", "UA": "UAH", "AE": "AED",
    "GB": "GBP", "US": "USD", "UY": "UYU", "UZ": "UZS", "VU": "VUV",
    "VE": "VES", "VN": "VND", "YE": "YER", "ZM": "ZMW", "ZW": "ZWL",
}

# Illustrative annual tuition magnitudes only — not market averages or real prices.
TUITION_BASE_BY_CURRENCY = {
    "GBP": 18000, "EUR": 9000, "USD": 22000, "CAD": 19000, "AUD": 21000,
    "NZD": 20000, "CHF": 14000, "SEK": 95000, "NOK": 100000, "DKK": 70000,
    "PLN": 16000, "CZK": 85000, "RON": 9000, "HUF": 2600000, "TRY": 90000,
    "RUB": 450000, "INR": 280000, "CNY": 45000, "JPY": 900000,
    "KRW": 12000000, "SGD": 22000, "ZAR": 60000, "BRL": 22000,
    "MXN": 120000, "ARS": 900000, "CLP": 6000000, "COP": 12000000,
    "PEN": 12000, "THB": 120000, "MYR": 25000, "IDR": 45000000,
    "PHP": 90000, "VND": 45000000, "PKR": 250000, "BDT": 200000,
    "LKR": 350000, "NGN": 1500000, "KES": 350000, "GHS": 25000,
    "EGP": 60000, "AED": 55000, "SAR": 45000, "QAR": 45000, "ILS": 35000,
    "XOF": 2000000, "XAF": 2000000, "KZT": 700000, "UAH": 45000,
    "UYU": 120000, "MAD": 35000, "TND": 12000, "DZD": 350000,
    "RSD": 600000, "BAM": 12000, "GEL": 9000, "AMD": 2500000,
    "ISK": 650000, "HRK": 60000, "BGN": 9000,
}
DEFAULT_TUITION_BASE = 8000
DEFAULT_CURRENCY = "USD"


def _digest(*parts: Any) -> bytes:
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).digest()


def _money(value: Decimal | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build_demo_details(number: int, country_code: str) -> dict[str, Any]:
    """Build deterministic, clearly fictional fee/amenity metadata for one college."""
    digest = _digest("mass-demo-v1", number, country_code)
    currency = CURRENCY_BY_COUNTRY.get(country_code, DEFAULT_CURRENCY)
    base = Decimal(TUITION_BASE_BY_CURRENCY.get(currency, DEFAULT_TUITION_BASE))
    tuition_base = int((base * (Decimal("0.75") + Decimal(digest[3] % 51) / 100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP))
    count = 6 + digest[2] % 5
    # Deterministic, university-specific ordering: each college gets a distinct
    # mix rather than the same handful of rotating facility lists.
    amenity_order = sorted(
        range(len(AMENITIES)),
        key=lambda index: (_digest("amenity", number, country_code, index), index),
    )
    amenities = [AMENITIES[index] for index in amenity_order[:count]]
    return {
        DEMO_DETAILS_KEY: {
            "currency": currency,
            "tuition_base": tuition_base,
            "mandatory_fee": 80 + (digest[4] % 9) * 90,
            "application_fee": 20 + (digest[5] % 6) * 15,
            "insurance": 120 + (digest[6] % 8) * 60,
            "period": "academic_year",
            "academic_year": "2026/27",
            "amenities": amenities,
            "campus_setting": CAMPUS_SETTINGS[digest[7] % len(CAMPUS_SETTINGS)],
            "variant": "v2",
            "status": "unverified",
            "notice": DEMO_NOTICE,
        }
    }


def get_demo_details(university: Any) -> dict[str, Any] | None:
    identifiers = getattr(university, "external_identifiers", None) or {}
    if not isinstance(identifiers, dict) or not identifiers.get("demo_fixture"):
        return None
    details = identifiers.get(DEMO_DETAILS_KEY)
    return details if isinstance(details, dict) else None


def is_mass_demo(university: Any) -> bool:
    return str(getattr(university, "slug", "")).startswith(MASS_SLUG_PREFIX)


def demo_department(university_slug: str | None, field_name: str | None) -> str | None:
    if university_slug and university_slug.startswith(MASS_SLUG_PREFIX) and field_name:
        return f"Department of {field_name}"
    return None


def demo_amenities(university: Any) -> list[str]:
    details = get_demo_details(university)
    return list(details.get("amenities") or []) if details else []


def demo_campus_setting(university: Any) -> str | None:
    details = get_demo_details(university)
    return details.get("campus_setting") if details else None


def demo_notice(university: Any) -> str | None:
    details = get_demo_details(university)
    return details.get("notice") if details else None


def demo_tuition_amount(program: Any, university: Any) -> Decimal | None:
    details = get_demo_details(university)
    if details is None:
        return None
    digest = _digest("tuition", getattr(university, "slug", ""), getattr(program, "slug", ""))
    factor = Decimal("0.78") + Decimal(digest[0] % 45) / 100
    return _money(Decimal(str(details.get("tuition_base", 0))) * factor)


def demo_fees(program: Any, university: Any) -> list[dict[str, Any]]:
    """Fees shaped like ``catalog._fee_item`` but explicitly unverified."""
    details = get_demo_details(university)
    if details is None:
        return []
    program_id = getattr(program, "id", None)
    currency = details.get("currency") or DEFAULT_CURRENCY
    period = details.get("period") or "academic_year"
    academic_year = details.get("academic_year")
    tuition = demo_tuition_amount(program, university)
    seed = str(program_id or getattr(program, "slug", ""))

    def item(suffix: str, fee_type: str, amount: Decimal | int, mandatory: bool,
             category: str) -> dict[str, Any]:
        return {
            "id": f"demo-fee-{seed}-{suffix}",
            "fee_type": fee_type,
            "amount": _money(amount),
            "currency": currency,
            "period": period,
            "academic_year": academic_year,
            "student_category": category,
            "is_mandatory": mandatory,
            "status": "unverified",
            "provenance": None,
        }

    items = []
    if tuition is not None:
        items.append(item("tuition", "tuition", tuition, True, "international_student"))
    items.extend([
        item("mandatory", "mandatory_fee", details.get("mandatory_fee", 0), True, "all_students"),
        item("application", "application_fee", details.get("application_fee", 0), False, "all_students"),
        item("insurance", "insurance", details.get("insurance", 0), False, "international_student"),
    ])
    return items


def demo_tuition_money(program: Any, university: Any) -> dict[str, Any] | None:
    tuition = next((fee for fee in demo_fees(program, university)
                    if fee["fee_type"] == "tuition"), None)
    if tuition is None:
        return None
    return {
        "value": tuition["amount"],
        "unit": tuition["currency"],
        "period": tuition["period"],
        "academic_year": tuition["academic_year"],
        "applicable_intake": None,
        "status": "unverified",
        "source": None,
    }


def demo_budget_items(program: Any, university: Any, scenario: str) -> dict[str, Decimal]:
    """Fictional full-program amounts in the fixture currency, not market data."""
    details = get_demo_details(university)
    if not details or not details.get("tuition_base"):
        return {}
    months = getattr(program, "duration_max_months", None) or 24
    years = Decimal(months) / 12
    base = Decimal(str(details["tuition_base"]))
    factor = {"low": Decimal("0.80"), "base": Decimal("1"), "high": Decimal("1.25")}[scenario]
    fees = {row["fee_type"]: _money(row["amount"] * years)
            for row in demo_fees(program, university)
            if row["fee_type"] in ("tuition", "mandatory_fee", "insurance")}
    return {
        **fees,
        "living": _money(base * Decimal("0.90") * years * factor),
        "travel_visa": _money(base * Decimal("0.12") * factor),
        "setup": _money(base * Decimal("0.08") * factor),
    }


def demo_exchange_rate(base: str, quote: str) -> Decimal | None:
    """Fixed demo-only ratios for catalogue currencies; not exchange-rate data."""
    currencies = set(CURRENCY_BY_COUNTRY.values()) | TUITION_BASE_BY_CURRENCY.keys()
    if base not in currencies or quote not in currencies:
        return None
    return (Decimal(TUITION_BASE_BY_CURRENCY.get(quote, DEFAULT_TUITION_BASE))
            / Decimal(TUITION_BASE_BY_CURRENCY.get(base, DEFAULT_TUITION_BASE)))
