"""Donor workflow operations: availability, responses, and voluntary history."""

from datetime import date, datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.orm import joinedload

from config import AVAILABILITY_STATUSES, DONATION_RECORD_STATUSES
from database.db import get_db
from database.models import (
    BloodRequests,
    DonorAvailability,
    DonationHistory,
    RequestResponses,
    UserProfiles,
)
from modules.location import calculate_distance_km
from modules.notifications import create_user_notification


def touch_donor_presence(donor_user_id: int) -> None:
    """Update donor last_seen_at timestamp when active inside the application."""
    with get_db() as db:
        avail = (
            db.query(DonorAvailability)
            .filter(DonorAvailability.donor_user_id == donor_user_id)
            .first()
        )
        if avail:
            avail.last_seen_at = datetime.now(timezone.utc)


def get_donor_availability(donor_user_id: int) -> DonorAvailability:
    with get_db() as db:
        avail = (
            db.query(DonorAvailability)
            .filter(DonorAvailability.donor_user_id == donor_user_id)
            .first()
        )
        if not avail:
            avail = DonorAvailability(
                donor_user_id=donor_user_id,
                status="Available",
                max_distance_km=25,
                last_seen_at=datetime.now(timezone.utc),
            )
            db.add(avail)
            db.flush()
            db.refresh(avail)
        return avail


def update_donor_availability(
    donor_user_id: int, status: str, max_distance_km: int, notes: str = ""
) -> Tuple[bool, str]:
    if status not in AVAILABILITY_STATUSES:
        return False, "Invalid availability status."
    now = datetime.now(timezone.utc)
    with get_db() as db:
        avail = (
            db.query(DonorAvailability)
            .filter(DonorAvailability.donor_user_id == donor_user_id)
            .first()
        )
        if avail:
            avail.status = status
            avail.max_distance_km = int(max_distance_km)
            avail.notes = (notes or "").strip()[:240]
            avail.last_seen_at = now
        else:
            db.add(
                DonorAvailability(
                    donor_user_id=donor_user_id,
                    status=status,
                    max_distance_km=int(max_distance_km),
                    notes=(notes or "").strip()[:240],
                    last_seen_at=now,
                )
            )
    return True, f"Availability updated to {status}."


def respond_to_request(
    request_id: int,
    donor_user_id: int,
    decision: str,
    consent_share_contact: bool = False,
    donor_message: str = "",
) -> Tuple[bool, str]:
    """Accept or decline a blood request and notify the patient."""
    if decision not in {"Accepted", "Declined"}:
        return False, "Response must be Accepted or Declined."

    with get_db() as db:
        req = db.query(BloodRequests).filter(BloodRequests.id == request_id).first()
        if not req:
            return False, "Blood request not found."
        if req.status in {"Cancelled", "Completed"}:
            return False, f"This request is already {req.status.lower()}."

        profile = (
            db.query(UserProfiles)
            .filter(UserProfiles.user_id == donor_user_id)
            .first()
        )
        dist = None
        if profile and profile.location_consent:
            dist = calculate_distance_km(
                profile.latitude, profile.longitude, req.latitude, req.longitude
            )

        existing = (
            db.query(RequestResponses)
            .filter(
                RequestResponses.request_id == request_id,
                RequestResponses.donor_user_id == donor_user_id,
            )
            .first()
        )
        if existing:
            existing.response_status = decision
            existing.consent_share_contact = (
                bool(consent_share_contact) if decision == "Accepted" else False
            )
            existing.donor_message = (donor_message or "").strip()[:300]
            existing.approximate_distance_km = dist
        else:
            db.add(
                RequestResponses(
                    request_id=request_id,
                    donor_user_id=donor_user_id,
                    response_status=decision,
                    consent_share_contact=(
                        bool(consent_share_contact) if decision == "Accepted" else False
                    ),
                    donor_message=(donor_message or "").strip()[:300],
                    approximate_distance_km=dist,
                )
            )

        if decision == "Accepted":
            req.status = "Accepted"

        patient_id = req.patient_user_id
        blood_group = req.required_blood_group
        hospital_name = req.hospital_name
        req_date = req.required_date.isoformat()

    title = (
        f"Donor Accepted Your {blood_group} Request"
        if decision == "Accepted"
        else f"Donor Declined Your {blood_group} Request"
    )
    msg = (
        f"A willing donor responded '{decision}' for {hospital_name}. "
        "Please coordinate with authorized blood bank professionals for final screening."
    )
    if decision == "Accepted" and consent_share_contact:
        msg += " Contact sharing consent was granted on the patient dashboard."

    create_user_notification(
        user_id=patient_id,
        request_id=request_id,
        category="response_update",
        title=title,
        message=msg,
        required_blood_group=blood_group,
        approximate_location=hospital_name,
        required_date_str=req_date,
    )
    return True, f"You {decision.lower()} this request."


def get_donor_all_responses(donor_user_id: int) -> List[RequestResponses]:
    """Return every accepted or declined response for the donor History timeline."""
    with get_db() as db:
        return (
            db.query(RequestResponses)
            .options(joinedload(RequestResponses.blood_request))
            .filter(RequestResponses.donor_user_id == donor_user_id)
            .order_by(RequestResponses.responded_at.desc())
            .all()
        )


def get_donor_accepted_responses(donor_user_id: int) -> List[RequestResponses]:
    with get_db() as db:
        return (
            db.query(RequestResponses)
            .options(joinedload(RequestResponses.blood_request))
            .filter(
                RequestResponses.donor_user_id == donor_user_id,
                RequestResponses.response_status == "Accepted",
            )
            .order_by(RequestResponses.responded_at.desc())
            .all()
        )


def add_donation_history(
    donor_user_id: int,
    donation_date: date,
    donation_location: str,
    donation_status: str,
    notes: str = "",
) -> Tuple[bool, str]:
    if donation_date > date.today():
        return False, "Donation date cannot be in the future."
    if len((donation_location or "").strip()) < 2:
        return False, "Please enter the donation center or hospital location."
    if donation_status not in DONATION_RECORD_STATUSES:
        return False, "Please select a valid donation status."

    with get_db() as db:
        db.add(
            DonationHistory(
                donor_user_id=donor_user_id,
                donation_date=donation_date,
                donation_location=donation_location.strip(),
                donation_status=donation_status,
                notes=(notes or "").strip()[:280],
            )
        )
    return True, "Donation history record saved (self-reported)."


def list_donation_history(donor_user_id: int) -> List[DonationHistory]:
    with get_db() as db:
        return (
            db.query(DonationHistory)
            .filter(DonationHistory.donor_user_id == donor_user_id)
            .order_by(DonationHistory.donation_date.desc())
            .all()
        )


def delete_donation_record(record_id: int, donor_user_id: int) -> Optional[str]:
    with get_db() as db:
        row = (
            db.query(DonationHistory)
            .filter(
                DonationHistory.id == record_id,
                DonationHistory.donor_user_id == donor_user_id,
            )
            .first()
        )
        if not row:
            return None
        db.delete(row)
        return "Record removed."
