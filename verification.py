"""Hospital verification, blood request verification, and suspicious reporting."""

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from database.db import get_db
from database.models import BloodRequests, Hospitals, Reports, UserProfiles


def submit_suspicious_report(
    request_id: int,
    reporter_user_id: int,
    reason: str,
    details: str = "",
) -> Tuple[bool, str]:
    """Allow users to report suspicious blood requests for admin review."""
    if len((reason or "").strip()) < 3:
        return False, "Please select or enter a reason for reporting."

    with get_db() as db:
        req = db.query(BloodRequests).filter(BloodRequests.id == request_id).first()
        if not req:
            return False, "Blood request not found."

        req.is_flagged_suspicious = True
        db.add(
            Reports(
                request_id=request_id,
                reporter_user_id=reporter_user_id,
                reason=reason.strip()[:120],
                details=(details or "").strip()[:1000],
                status="Open",
            )
        )
    return True, "Report submitted. Administrators will review this request."


def list_hospitals(only_verified: bool = False) -> List[Hospitals]:
    with get_db() as db:
        q = db.query(Hospitals)
        if only_verified:
            q = q.filter(Hospitals.is_verified.is_(True))
        return q.order_by(Hospitals.is_verified.desc(), Hospitals.name.asc()).all()


def add_hospital(
    name: str,
    city: str,
    address_area: str,
    contact_number: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    submitted_by_user_id: Optional[int] = None,
    registration_notes: str = "",
    facility_type: str = "Hospital",
) -> Tuple[bool, str]:
    if len((name or "").strip()) < 2 or len((city or "").strip()) < 2:
        return False, "Facility name and city are required."
    clean_type = "Blood Bank" if facility_type == "Blood Bank" else "Hospital"

    with get_db() as db:
        db.add(
            Hospitals(
                name=name.strip(),
                facility_type=clean_type,
                city=city.strip(),
                address_area=(address_area or city).strip(),
                contact_number=(contact_number or "").strip() or None,
                latitude=float(latitude) if latitude is not None else None,
                longitude=float(longitude) if longitude is not None else None,
                is_verified=False,
                submitted_by_user_id=submitted_by_user_id,
                registration_notes=(registration_notes or "").strip()[:500] or None,
            )
        )
    return True, f"{clean_type} submitted and pending administrator verification."


def set_hospital_verification(
    hospital_id: int, admin_user_id: int, verified: bool
) -> Tuple[bool, str]:
    with get_db() as db:
        hosp = db.query(Hospitals).filter(Hospitals.id == hospital_id).first()
        if not hosp:
            return False, "Hospital record not found."
        hosp.is_verified = bool(verified)
        hosp.verified_by_admin_id = admin_user_id if verified else None
        hosp.verified_at = datetime.now(timezone.utc) if verified else None
    label = "verified" if verified else "marked unverified"
    return True, f"Facility {label}."


def set_request_verification(request_id: int, verified: bool) -> Tuple[bool, str]:
    """Allow administrators to verify or unverify a blood request."""
    with get_db() as db:
        req = db.query(BloodRequests).filter(BloodRequests.id == request_id).first()
        if not req:
            return False, "Blood request not found."
        req.is_verified_by_admin = bool(verified)
        req.verified_at = datetime.now(timezone.utc) if verified else None
        if verified:
            req.is_flagged_suspicious = False
    return True, f"Request #{request_id} {'verified' if verified else 'unverified'}."


def set_donor_verification(donor_user_id: int, verified: bool) -> Tuple[bool, str]:
    """Allow administrators to explicitly verify a donor profile (never automatic)."""
    with get_db() as db:
        profile = (
            db.query(UserProfiles).filter(UserProfiles.user_id == donor_user_id).first()
        )
        if not profile:
            return False, "Donor profile must be completed before verification."
        profile.is_verified_donor = bool(verified)
    return True, f"Donor {'verified' if verified else 'marked unverified'}."
