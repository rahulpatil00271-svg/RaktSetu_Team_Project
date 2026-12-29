"""Dedicated History query service for patient requests and donor records."""

from datetime import date
from typing import List, Tuple

from database.models import BloodRequests, DonationHistory, RequestResponses
from modules.donor import get_donor_all_responses, list_donation_history
from modules.patient import get_patient_requests


def filter_patient_history(
    user_id: int,
    search_query: str = "",
    status_filter: str = "All",
    date_from: date = date(2000, 1, 1),
    date_to: date = date(2099, 12, 31),
) -> List[BloodRequests]:
    """Retrieve and filter actual patient blood request history from the database."""
    q = (search_query or "").strip().lower()
    items = get_patient_requests(user_id)
    out: List[BloodRequests] = []
    for req in items:
        if status_filter != "All" and req.status != status_filter:
            continue
        if not (date_from <= req.required_date <= date_to):
            continue
        hay = f"{req.required_blood_group} {req.hospital_name} {req.hospital_location} {req.city} {req.status}".lower()
        if q and q not in hay:
            continue
        out.append(req)
    return out


def filter_donor_donations(
    user_id: int,
    search_query: str = "",
    date_from: date = date(2000, 1, 1),
    date_to: date = date(2099, 12, 31),
) -> List[DonationHistory]:
    q = (search_query or "").strip().lower()
    records = list_donation_history(user_id)
    out: List[DonationHistory] = []
    for rec in records:
        if not (date_from <= rec.donation_date <= date_to):
            continue
        hay = f"{rec.donation_location} {rec.donation_status} {rec.notes or ''}".lower()
        if q and q not in hay:
            continue
        out.append(rec)
    return out


def filter_donor_responses(
    user_id: int,
    search_query: str = "",
    date_from: date = date(2000, 1, 1),
    date_to: date = date(2099, 12, 31),
) -> List[Tuple[RequestResponses, BloodRequests]]:
    q = (search_query or "").strip().lower()
    out: List[Tuple[RequestResponses, BloodRequests]] = []
    for resp in get_donor_all_responses(user_id):
        req_obj = resp.blood_request
        if not req_obj:
            continue
        if not (date_from <= req_obj.required_date <= date_to):
            continue
        hay = f"{req_obj.required_blood_group} {req_obj.hospital_name} {req_obj.city} {resp.response_status}".lower()
        if q and q not in hay:
            continue
        out.append((resp, req_obj))
    return out
