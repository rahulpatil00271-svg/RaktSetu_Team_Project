"""Python preliminary donor matching engine & live map query engine.

IMPORTANT: Blood group matching here is strictly for preliminary donor discovery.
Actual medical compatibility and donor eligibility MUST be confirmed by authorized
blood bank professionals using clinical crossmatching and screening.
"""

from typing import Dict, List, Optional

from sqlalchemy.orm import joinedload

from config import PRELIMINARY_COMPATIBLE_DONORS
from database.db import get_db
from database.models import (
    BloodRequests,
    DonorAvailability,
    Hospitals,
    UserProfiles,
    Users,
)
from modules.location import approximate_coords, calculate_distance_km
from utils.security import mask_contact


def get_preliminary_blood_groups(required_blood_group: str) -> List[str]:
    """Return preliminary ABO/Rh donor blood groups for discovery search."""
    return PRELIMINARY_COMPATIBLE_DONORS.get(required_blood_group, [required_blood_group])


def find_matching_donors(
    blood_request: BloodRequests,
    max_distance_km: int = 25,
    only_available: bool = True,
    require_notification_opt_in: bool = False,
) -> List[Dict]:
    """Find potential matching donors sorted closest-first using live DB records.

    Respects donor discovery consent (`donor_discovery_enabled`) and location consent.
    Never exposes exact home addresses or unconsented phone numbers.
    """
    compatible_groups = get_preliminary_blood_groups(blood_request.required_blood_group)
    matches: List[Dict] = []

    with get_db() as db:
        donors = (
            db.query(Users)
            .options(
                joinedload(Users.profile),
                joinedload(Users.availability),
                joinedload(Users.donations),
            )
            .filter(
                Users.role == "donor",
                Users.is_active.is_(True),
                Users.id != blood_request.patient_user_id,
            )
            .all()
        )

        for donor in donors:
            profile: Optional[UserProfiles] = donor.profile
            if not profile:
                continue
            if not profile.donor_discovery_enabled:
                continue
            if profile.blood_group not in compatible_groups:
                continue

            avail: Optional[DonorAvailability] = donor.availability
            avail_status = avail.status if avail else "Available"
            donor_radius = avail.max_distance_km if avail else 25
            if only_available and avail_status != "Available":
                continue

            if require_notification_opt_in and not profile.notify_in_app:
                continue

            distance_km = calculate_distance_km(
                blood_request.latitude,
                blood_request.longitude,
                profile.latitude if profile.location_consent else None,
                profile.longitude if profile.location_consent else None,
            )
            same_city = profile.city.strip().lower() == blood_request.city.strip().lower()

            if distance_km is not None:
                if distance_km > max_distance_km:
                    continue
            elif not same_city:
                continue

            latest_donation = None
            donation_count = len(donor.donations)
            if donor.donations:
                latest_donation = max(donor.donations, key=lambda d: d.donation_date).donation_date

            approx_lat, approx_lon = approximate_coords(
                profile.latitude if profile.location_consent else None,
                profile.longitude if profile.location_consent else None,
            )

            matches.append(
                {
                    "donor_user_id": donor.id,
                    "display_name": donor.full_name,
                    "blood_group": profile.blood_group,
                    "city": profile.city,
                    "location_label": profile.location_label,
                    "latitude": approx_lat,
                    "longitude": approx_lon,
                    "distance_km": distance_km,
                    "same_city": same_city,
                    "availability_status": avail_status,
                    "donor_max_distance_km": donor_radius,
                    "notify_in_app": profile.notify_in_app,
                    "self_reported_donations": donation_count,
                    "last_reported_donation": (
                        latest_donation.isoformat() if latest_donation else "None recorded"
                    ),
                    "contact_preview": mask_contact(donor.mobile_number),
                    "consent_contact_sharing": profile.consent_contact_sharing,
                    "email_preview": mask_contact(donor.email),
                }
            )

    matches.sort(
        key=lambda item: (
            0 if item["distance_km"] is not None else 1,
            item["distance_km"] if item["distance_km"] is not None else 9999.0,
            0 if item["blood_group"] == blood_request.required_blood_group else 1,
        )
    )
    return matches


def query_live_map_data(
    center_lat: Optional[float],
    center_lon: Optional[float],
    city_filter: str = "",
    radius_km: int = 25,
    blood_group_filter: str = "All",
    exclude_user_id: Optional[int] = None,
) -> Dict:
    """Query actual consenting donors, active requests, and verified hospitals for Live Donor Map.

    Zero hardcoded coordinates or fabricated donor counts.
    """
    compatible_set = (
        set(get_preliminary_blood_groups(blood_group_filter))
        if blood_group_filter != "All"
        else None
    )
    city_norm = (city_filter or "").strip().lower()

    donor_markers: List[Dict] = []
    request_markers: List[Dict] = []
    hospital_markers: List[Dict] = []
    matching_donor_count = 0

    with get_db() as db:
        donors = (
            db.query(Users)
            .options(joinedload(Users.profile), joinedload(Users.availability))
            .filter(Users.role == "donor", Users.is_active.is_(True))
            .all()
        )
        for d in donors:
            if exclude_user_id and d.id == exclude_user_id:
                continue
            prof = d.profile
            if not prof or not prof.donor_discovery_enabled:
                continue
            avail = d.availability
            if avail and avail.status != "Available":
                continue

            d_lat = prof.latitude if prof.location_consent else None
            d_lon = prof.longitude if prof.location_consent else None
            dist = calculate_distance_km(center_lat, center_lon, d_lat, d_lon)

            if dist is not None:
                if dist > radius_km:
                    continue
            elif city_norm:
                if city_norm not in prof.city.lower() and city_norm not in prof.location_label.lower():
                    continue
            elif center_lat is not None and center_lon is not None:
                continue

            is_match = compatible_set is None or prof.blood_group in compatible_set
            if is_match:
                matching_donor_count += 1

            approx_lat, approx_lon = approximate_coords(d_lat, d_lon)
            donor_markers.append(
                {
                    "donor_user_id": d.id,
                    "blood_group": prof.blood_group,
                    "location_label": prof.location_label,
                    "city": prof.city,
                    "latitude": approx_lat,
                    "longitude": approx_lon,
                    "distance_km": dist,
                    "matches_filter": is_match,
                    "availability_status": avail.status if avail else "Available",
                }
            )

        active_reqs = (
            db.query(BloodRequests)
            .options(joinedload(BloodRequests.hospital))
            .filter(BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]))
            .all()
        )
        for r in active_reqs:
            if compatible_set and r.required_blood_group not in compatible_set:
                continue
            dist = calculate_distance_km(center_lat, center_lon, r.latitude, r.longitude)
            if dist is not None:
                if dist > radius_km:
                    continue
            elif city_norm:
                if city_norm not in r.city.lower() and city_norm not in r.hospital_location.lower():
                    continue
            elif center_lat is not None and center_lon is not None:
                continue

            approx_lat, approx_lon = approximate_coords(r.latitude, r.longitude)
            request_markers.append(
                {
                    "request_id": r.id,
                    "required_blood_group": r.required_blood_group,
                    "units_required": r.units_required,
                    "hospital_name": r.hospital_name,
                    "hospital_location": r.hospital_location,
                    "hospital_verified": bool(r.hospital and r.hospital.is_verified),
                    "is_verified_by_admin": bool(r.is_verified_by_admin),
                    "city": r.city,
                    "latitude": approx_lat,
                    "longitude": approx_lon,
                    "distance_km": dist,
                    "emergency_priority": r.emergency_priority,
                    "required_date": r.required_date.isoformat(),
                    "status": r.status,
                }
            )

        hospitals = db.query(Hospitals).filter(Hospitals.is_verified.is_(True)).all()
        for h in hospitals:
            dist = calculate_distance_km(center_lat, center_lon, h.latitude, h.longitude)
            if dist is not None:
                if dist > radius_km:
                    continue
            elif city_norm:
                if city_norm not in h.city.lower() and city_norm not in h.address_area.lower():
                    continue
            elif center_lat is not None and center_lon is not None:
                continue

            hospital_markers.append(
                {
                    "hospital_id": h.id,
                    "name": h.name,
                    "city": h.city,
                    "address_area": h.address_area,
                    "contact_number": h.contact_number or "Not listed",
                    "latitude": h.latitude,
                    "longitude": h.longitude,
                    "distance_km": dist,
                }
            )

    donor_markers.sort(
        key=lambda x: (0 if x["distance_km"] is not None else 1, x["distance_km"] or 9999.0)
    )
    request_markers.sort(
        key=lambda x: (0 if x["distance_km"] is not None else 1, x["distance_km"] or 9999.0)
    )

    return {
        "donors": donor_markers,
        "requests": request_markers,
        "hospitals": hospital_markers,
        "stats": {
            "available_donors_nearby": len(donor_markers),
            "matching_blood_group_donors": matching_donor_count,
            "active_requests_nearby": len(request_markers),
            "verified_hospitals_nearby": len(hospital_markers),
        },
    }


def find_matching_requests_for_donor(
    donor_user_id: int,
    max_distance_km: int = 25,
) -> List[Dict]:
    """Return active blood requests relevant to the donor, sorted by priority & proximity."""
    results: List[Dict] = []
    priority_rank = {"Critical": 0, "High": 1, "Standard": 2}

    with get_db() as db:
        profile = (
            db.query(UserProfiles).filter(UserProfiles.user_id == donor_user_id).first()
        )
        if not profile:
            return []

        active_requests = (
            db.query(BloodRequests)
            .options(joinedload(BloodRequests.hospital), joinedload(BloodRequests.responses))
            .filter(
                BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]),
                BloodRequests.patient_user_id != donor_user_id,
            )
            .all()
        )

        for req in active_requests:
            compatible_groups = get_preliminary_blood_groups(req.required_blood_group)
            if profile.blood_group not in compatible_groups:
                continue

            distance_km = calculate_distance_km(
                profile.latitude if profile.location_consent else None,
                profile.longitude if profile.location_consent else None,
                req.latitude,
                req.longitude,
            )
            same_city = profile.city.strip().lower() == req.city.strip().lower()

            if distance_km is not None:
                if distance_km > max_distance_km:
                    continue
            elif not same_city:
                continue

            existing_resp = next(
                (r for r in req.responses if r.donor_user_id == donor_user_id), None
            )
            approx_lat, approx_lon = approximate_coords(req.latitude, req.longitude)

            results.append(
                {
                    "request_id": req.id,
                    "required_blood_group": req.required_blood_group,
                    "units_required": req.units_required,
                    "patient_name": req.patient_name,
                    "hospital_name": req.hospital_name,
                    "hospital_location": req.hospital_location,
                    "hospital_verified": bool(req.hospital and req.hospital.is_verified),
                    "is_verified_by_admin": bool(req.is_verified_by_admin),
                    "city": req.city,
                    "latitude": approx_lat,
                    "longitude": approx_lon,
                    "distance_km": distance_km,
                    "emergency_priority": req.emergency_priority,
                    "required_date": req.required_date.isoformat(),
                    "additional_info": req.additional_info or "",
                    "status": req.status,
                    "is_flagged": req.is_flagged_suspicious,
                    "my_response": existing_resp.response_status if existing_resp else None,
                }
            )

    results.sort(
        key=lambda item: (
            priority_rank.get(item["emergency_priority"], 3),
            0 if item["distance_km"] is not None else 1,
            item["distance_km"] if item["distance_km"] is not None else 9999.0,
        )
    )
    return results
