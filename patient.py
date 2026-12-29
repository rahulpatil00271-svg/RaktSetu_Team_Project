"""Patient workflow operations: create, view, track, and cancel blood requests."""

from datetime import date
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import joinedload

from database.db import get_db
from database.models import BloodRequests, Hospitals, RequestResponses, Users
from modules.matching import find_matching_donors
from modules.notifications import create_match_notifications, create_user_notification
from utils.validators import validate_blood_request, validate_coordinates


def create_blood_request(
    patient_user_id: int,
    required_blood_group: str,
    units_required: int,
    patient_name: str,
    hospital_name: str,
    hospital_location: str,
    city: str,
    latitude: Optional[float],
    longitude: Optional[float],
    emergency_priority: str,
    required_date: date,
    additional_info: str = "",
    search_radius_km: int = 25,
    contact_sharing_consent: bool = True,
) -> Tuple[bool, str, Optional[BloodRequests], int]:
    """Create a blood request, run preliminary matching, and notify matching donors."""
    ok, msg = validate_blood_request(
        required_blood_group,
        units_required,
        patient_name,
        hospital_name,
        hospital_location,
        city,
        emergency_priority,
        required_date,
    )
    if not ok:
        return False, msg, None, 0

    ok, msg = validate_coordinates(latitude, longitude)
    if not ok:
        return False, msg, None, 0

    with get_db() as db:
        hospital = (
            db.query(Hospitals)
            .filter(
                Hospitals.name.ilike(hospital_name.strip()),
                Hospitals.city.ilike(city.strip()),
            )
            .first()
        )

        new_req = BloodRequests(
            patient_user_id=patient_user_id,
            hospital_id=hospital.id if hospital else None,
            required_blood_group=required_blood_group,
            units_required=int(units_required),
            patient_name=patient_name.strip(),
            hospital_name=hospital_name.strip(),
            hospital_location=hospital_location.strip(),
            city=city.strip(),
            latitude=float(latitude) if latitude is not None else None,
            longitude=float(longitude) if longitude is not None else None,
            emergency_priority=emergency_priority,
            required_date=required_date,
            additional_info=(additional_info or "").strip(),
            status="Pending",
            contact_sharing_consent=bool(contact_sharing_consent),
        )
        db.add(new_req)
        db.flush()
        db.refresh(new_req)

    matches = find_matching_donors(
        new_req,
        max_distance_km=search_radius_km,
        only_available=True,
        require_notification_opt_in=True,
    )
    notified_count = create_match_notifications(new_req, matches)

    if matches:
        with get_db() as db:
            req_row = db.query(BloodRequests).filter(BloodRequests.id == new_req.id).first()
            if req_row and req_row.status == "Pending":
                req_row.status = "Donor Found"
                new_req.status = "Donor Found"

    return (
        True,
        f"Request submitted. Found {len(matches)} preliminary match(es) "
        f"and created {notified_count} in-app notification(s).",
        new_req,
        len(matches),
    )


def get_patient_requests(patient_user_id: int) -> List[BloodRequests]:
    with get_db() as db:
        return (
            db.query(BloodRequests)
            .options(
                joinedload(BloodRequests.hospital),
                joinedload(BloodRequests.responses)
                .joinedload(RequestResponses.donor)
                .joinedload(Users.profile),
            )
            .filter(BloodRequests.patient_user_id == patient_user_id)
            .order_by(BloodRequests.created_at.desc())
            .all()
        )


def cancel_blood_request(request_id: int, patient_user_id: int) -> Tuple[bool, str]:
    with get_db() as db:
        req = (
            db.query(BloodRequests)
            .options(joinedload(BloodRequests.responses))
            .filter(
                BloodRequests.id == request_id,
                BloodRequests.patient_user_id == patient_user_id,
            )
            .first()
        )
        if not req:
            return False, "Request not found."
        if req.status in {"Completed", "Cancelled"}:
            return False, f"This request is already {req.status.lower()}."
        req.status = "Cancelled"
        accepted_donors = [
            r.donor_user_id for r in req.responses if r.response_status == "Accepted"
        ]
        req_group = req.required_blood_group
        req_hosp = req.hospital_name

    for donor_id in accepted_donors:
        create_user_notification(
            user_id=donor_id,
            request_id=request_id,
            category="request_update",
            title=f"Request Cancelled ({req_group})",
            message=f"The blood request at {req_hosp} has been cancelled by the patient.",
            required_blood_group=req_group,
        )

    return True, "Blood request cancelled."


def mark_request_completed(request_id: int, patient_user_id: int) -> Tuple[bool, str]:
    with get_db() as db:
        req = (
            db.query(BloodRequests)
            .filter(
                BloodRequests.id == request_id,
                BloodRequests.patient_user_id == patient_user_id,
            )
            .first()
        )
        if not req:
            return False, "Request not found."
        if req.status == "Cancelled":
            return False, "Cancelled requests cannot be marked completed."
        req.status = "Completed"
    return True, "Request marked as completed."


def build_response_rows(req: BloodRequests) -> List[Dict]:
    """Return donor responses with consent-based contact visibility."""
    rows: List[Dict] = []
    for resp in req.responses:
        donor = resp.donor
        if not donor:
            continue
        can_share = (
            resp.response_status == "Accepted"
            and resp.consent_share_contact
            and req.contact_sharing_consent
        )
        rows.append(
            {
                "response_id": resp.id,
                "donor_name": donor.full_name,
                "blood_group": donor.profile.blood_group if donor.profile else "N/A",
                "response_status": resp.response_status,
                "approx_distance_km": resp.approximate_distance_km,
                "message": resp.donor_message or "",
                "contact_shared": can_share,
                "mobile": donor.mobile_number if can_share else "Hidden (consent pending)",
                "email": donor.email if can_share else "Hidden (consent pending)",
                "responded_at": resp.responded_at.strftime("%Y-%m-%d %H:%M"),
            }
        )
    return rows
