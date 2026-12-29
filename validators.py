"""Input validation helpers for forms, profiles, locations, and URLs."""

import re
from datetime import date
from typing import Optional, Tuple
from urllib.parse import urlparse

from config import BLOOD_GROUPS, GENDERS, PRIORITY_LEVELS

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
MOBILE_DIGITS_REGEX = re.compile(r"^\+?[0-9][0-9\s\-]{7,17}$")


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def normalize_mobile(mobile: str) -> str:
    return re.sub(r"[\s\-]", "", (mobile or "").strip())


def validate_full_name(name: str) -> Tuple[bool, str]:
    cleaned = (name or "").strip()
    if len(cleaned) < 2:
        return False, "Please enter a full name (at least 2 characters)."
    if len(cleaned) > 120:
        return False, "Full name must be 120 characters or fewer."
    return True, ""


def validate_email(email: str) -> Tuple[bool, str]:
    cleaned = normalize_email(email)
    if not cleaned or not EMAIL_REGEX.match(cleaned):
        return False, "Please enter a valid email address."
    return True, ""


def validate_mobile(mobile: str) -> Tuple[bool, str]:
    raw = (mobile or "").strip()
    if not raw or not MOBILE_DIGITS_REGEX.match(raw):
        return False, "Please enter a valid mobile number (8 to 15 digits)."
    digits_only = re.sub(r"\D", "", raw)
    if len(digits_only) < 8 or len(digits_only) > 15:
        return False, "Mobile number must contain between 8 and 15 digits."
    return True, ""


def validate_password(password: str, confirm_password: Optional[str] = None) -> Tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        return False, "Password should include at least one letter and one number."
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match."
    return True, ""


def validate_age(age: int) -> Tuple[bool, str]:
    """Validate realistic human age input without declaring medical eligibility."""
    try:
        age_val = int(age)
    except (TypeError, ValueError):
        return False, "Age must be a whole number."
    if age_val < 1 or age_val > 120:
        return False, "Please enter a valid age between 1 and 120."
    return True, ""


def validate_gender(gender: str) -> Tuple[bool, str]:
    if gender not in GENDERS:
        return False, "Please select a gender option from the list."
    return True, ""


def validate_blood_group(blood_group: str) -> Tuple[bool, str]:
    if blood_group not in BLOOD_GROUPS:
        return False, "Please select a valid blood group."
    return True, ""


def validate_coordinates(lat: Optional[float], lon: Optional[float]) -> Tuple[bool, str]:
    if lat is None and lon is None:
        return True, ""
    if lat is None or lon is None:
        return False, "Provide both latitude and longitude, or leave both empty."
    if not (-90.0 <= float(lat) <= 90.0) or not (-180.0 <= float(lon) <= 180.0):
        return False, "Latitude must be between -90 and 90, longitude between -180 and 180."
    return True, ""


def validate_blood_request(
    blood_group: str,
    units: int,
    patient_name: str,
    hospital_name: str,
    hospital_location: str,
    city: str,
    priority: str,
    required_date: date,
) -> Tuple[bool, str]:
    ok, msg = validate_blood_group(blood_group)
    if not ok:
        return False, msg
    if int(units) < 1 or int(units) > 20:
        return False, "Units required must be between 1 and 20."
    if len((patient_name or "").strip()) < 2:
        return False, "Please enter the patient's name."
    if len((hospital_name or "").strip()) < 2:
        return False, "Please enter the hospital or blood bank name."
    if len((hospital_location or "").strip()) < 3:
        return False, "Please enter the hospital area or address."
    if len((city or "").strip()) < 2:
        return False, "Please enter the city."
    if priority not in PRIORITY_LEVELS:
        return False, "Please choose a valid priority level."
    if required_date < date.today():
        return False, "Required date cannot be in the past."
    return True, ""


def is_safe_http_url(url: str) -> bool:
    """Allow only http/https schemes for external navigation links."""
    parsed = urlparse((url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
