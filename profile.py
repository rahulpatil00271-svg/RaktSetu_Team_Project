"""User profile creation, completion check, and privacy settings operations."""

from typing import Optional, Tuple

from database.db import get_db
from database.models import UserProfiles, Users
from utils.validators import (
    normalize_mobile,
    validate_age,
    validate_blood_group,
    validate_coordinates,
    validate_full_name,
    validate_gender,
    validate_mobile,
)


def get_user_profile(user_id: int) -> Optional[UserProfiles]:
    """Fetch a user's profile row if completed."""
    with get_db() as db:
        return db.query(UserProfiles).filter(UserProfiles.user_id == user_id).first()


def is_profile_complete(user_id: int) -> bool:
    return get_user_profile(user_id) is not None


def upsert_user_profile(
    user_id: int,
    age: int,
    gender: str,
    blood_group: str,
    location_label: str,
    city: str,
    latitude: Optional[float],
    longitude: Optional[float],
    location_consent: bool,
    full_name: str,
    mobile_number: str,
    donor_discovery_enabled: bool = True,
    notify_in_app: bool = True,
    notify_email_future: bool = False,
    notify_sms_future: bool = False,
    notify_browser_future: bool = False,
    consent_contact_sharing: bool = False,
) -> Tuple[bool, str]:
    """Validate and save user profile fields (Age, Gender, Blood Group, Location)."""
    ok, msg = validate_age(age)
    if not ok:
        return False, msg
    ok, msg = validate_gender(gender)
    if not ok:
        return False, msg
    ok, msg = validate_blood_group(blood_group)
    if not ok:
        return False, msg
    if len((location_label or "").strip()) < 2:
        return False, "Please enter your area or neighborhood name."
    if len((city or "").strip()) < 2:
        return False, "Please enter your city."

    if location_consent:
        ok, msg = validate_coordinates(latitude, longitude)
        if not ok:
            return False, msg
        lat_to_save = float(latitude) if latitude is not None else None
        lon_to_save = float(longitude) if longitude is not None else None
    else:
        lat_to_save = None
        lon_to_save = None

    ok, msg = validate_full_name(full_name)
    if not ok:
        return False, msg
    ok, msg = validate_mobile(mobile_number)
    if not ok:
        return False, msg
    clean_mobile = normalize_mobile(mobile_number)

    with get_db() as db:
        user = db.query(Users).filter(Users.id == user_id).first()
        if not user:
            return False, "User account not found."

        dup = (
            db.query(Users)
            .filter(Users.mobile_number == clean_mobile, Users.id != user_id)
            .first()
        )
        if dup:
            return False, "That mobile number is already used by another account."

        user.full_name = full_name.strip()
        user.mobile_number = clean_mobile

        profile = db.query(UserProfiles).filter(UserProfiles.user_id == user_id).first()
        if profile:
            profile.age = int(age)
            profile.gender = gender
            profile.blood_group = blood_group
            profile.location_label = location_label.strip()
            profile.city = city.strip()
            profile.latitude = lat_to_save
            profile.longitude = lon_to_save
            profile.location_consent = bool(location_consent)
            profile.donor_discovery_enabled = bool(donor_discovery_enabled)
            profile.notify_in_app = bool(notify_in_app)
            profile.notify_email_future = bool(notify_email_future)
            profile.notify_sms_future = bool(notify_sms_future)
            profile.notify_browser_future = bool(notify_browser_future)
            profile.consent_contact_sharing = bool(consent_contact_sharing)
        else:
            profile = UserProfiles(
                user_id=user_id,
                age=int(age),
                gender=gender,
                blood_group=blood_group,
                location_label=location_label.strip(),
                city=city.strip(),
                latitude=lat_to_save,
                longitude=lon_to_save,
                location_consent=bool(location_consent),
                donor_discovery_enabled=bool(donor_discovery_enabled),
                notify_in_app=bool(notify_in_app),
                notify_email_future=bool(notify_email_future),
                notify_sms_future=bool(notify_sms_future),
                notify_browser_future=bool(notify_browser_future),
                consent_contact_sharing=bool(consent_contact_sharing),
            )
            db.add(profile)

    return True, "Your profile has been saved."


def update_privacy_settings(
    user_id: int,
    donor_discovery_enabled: bool,
    location_consent: bool,
    consent_contact_sharing: bool,
    notify_in_app: bool,
    notify_email_future: bool = False,
    notify_sms_future: bool = False,
    notify_browser_future: bool = False,
) -> Tuple[bool, str]:
    """Update user privacy, discovery, location-sharing, and alert preferences."""
    with get_db() as db:
        profile = db.query(UserProfiles).filter(UserProfiles.user_id == user_id).first()
        if not profile:
            return False, "Please complete your profile before updating privacy settings."
        profile.donor_discovery_enabled = bool(donor_discovery_enabled)
        profile.location_consent = bool(location_consent)
        if not location_consent:
            profile.latitude = None
            profile.longitude = None
        profile.consent_contact_sharing = bool(consent_contact_sharing)
        profile.notify_in_app = bool(notify_in_app)
        profile.notify_email_future = bool(notify_email_future)
        profile.notify_sms_future = bool(notify_sms_future)
        profile.notify_browser_future = bool(notify_browser_future)
    return True, "Privacy and notification settings updated."
