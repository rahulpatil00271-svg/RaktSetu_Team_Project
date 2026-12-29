"""Administrator analytics, public landing stats, moderation, and report resolution."""

from datetime import datetime, timezone
from typing import Dict, List, Tuple

import pandas as pd
from sqlalchemy.orm import joinedload

from config import REQUEST_STATUSES
from database.db import get_db
from database.models import (
    BloodRequests,
    DonorAvailability,
    HealthcareProviders,
    Hospitals,
    MedicalKnowledge,
    Reports,
    UserProfiles,
    Users,
)


def get_public_platform_stats() -> Dict[str, int]:
    """Return real aggregate counts for the landing page (no fake or hardcoded numbers)."""
    with get_db() as db:
        registered_users = db.query(Users).filter(Users.is_active.is_(True)).count()
        available_donors = (
            db.query(Users)
            .join(UserProfiles, UserProfiles.user_id == Users.id)
            .outerjoin(DonorAvailability, DonorAvailability.donor_user_id == Users.id)
            .filter(
                Users.role == "donor",
                Users.is_active.is_(True),
                UserProfiles.donor_discovery_enabled.is_(True),
                (DonorAvailability.status == "Available") | (DonorAvailability.id.is_(None)),
            )
            .count()
        )
        active_requests = (
            db.query(BloodRequests)
            .filter(BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]))
            .count()
        )
        verified_hospitals = (
            db.query(Hospitals).filter(Hospitals.is_verified.is_(True)).count()
        )
        healthcare_providers = (
            db.query(HealthcareProviders)
            .filter(HealthcareProviders.is_verified.is_(True))
            .count()
        )
        knowledge_articles = (
            db.query(MedicalKnowledge)
            .filter(MedicalKnowledge.is_active.is_(True))
            .count()
        )
        return {
            "registered_users": registered_users,
            "available_donors": available_donors,
            "active_requests": active_requests,
            "verified_hospitals": verified_hospitals,
            "healthcare_providers": healthcare_providers,
            "knowledge_articles": knowledge_articles,
        }


def get_admin_metrics() -> Dict[str, int]:
    with get_db() as db:
        total_users = db.query(Users).count()
        total_donors = db.query(Users).filter(Users.role == "donor").count()
        total_patients = db.query(Users).filter(Users.role == "patient").count()
        available_donors = (
            db.query(Users)
            .outerjoin(DonorAvailability, DonorAvailability.donor_user_id == Users.id)
            .filter(
                Users.role == "donor",
                Users.is_active.is_(True),
                (DonorAvailability.status == "Available") | (DonorAvailability.id.is_(None)),
            )
            .count()
        )
        active_requests = (
            db.query(BloodRequests)
            .filter(BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]))
            .count()
        )
        completed_requests = (
            db.query(BloodRequests).filter(BloodRequests.status == "Completed").count()
        )
        pending_verification = (
            db.query(Hospitals).filter(Hospitals.is_verified.is_(False)).count()
            + db.query(HealthcareProviders).filter(HealthcareProviders.is_verified.is_(False)).count()
            + db.query(BloodRequests)
            .filter(
                BloodRequests.is_verified_by_admin.is_(False),
                BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]),
            )
            .count()
        )
        reported_requests = (
            db.query(BloodRequests)
            .filter(BloodRequests.is_flagged_suspicious.is_(True))
            .count()
        )
        total_hospitals = db.query(Hospitals).count()
        verified_hospitals = (
            db.query(Hospitals).filter(Hospitals.is_verified.is_(True)).count()
        )
        total_providers = db.query(HealthcareProviders).count()
        knowledge_articles = (
            db.query(MedicalKnowledge).filter(MedicalKnowledge.is_active.is_(True)).count()
        )
        return {
            "total_users": total_users,
            "total_donors": total_donors,
            "total_patients": total_patients,
            "available_donors": available_donors,
            "active_requests": active_requests,
            "completed_requests": completed_requests,
            "pending_verification": pending_verification,
            "reported_requests": reported_requests,
            "total_hospitals": total_hospitals,
            "verified_hospitals": verified_hospitals,
            "healthcare_providers": total_providers,
            "knowledge_articles": knowledge_articles,
        }


def get_users_dataframe() -> pd.DataFrame:
    with get_db() as db:
        users = (
            db.query(Users)
            .options(joinedload(Users.profile), joinedload(Users.availability))
            .order_by(Users.created_at.desc())
            .all()
        )
        rows = [
            {
                "ID": u.id,
                "Name": u.full_name,
                "Email": u.email,
                "Role": u.role.title(),
                "Blood Group": u.profile.blood_group if u.profile else "Incomplete",
                "City": u.profile.city if u.profile else "-",
                "Availability": (
                    u.availability.status if (u.role == "donor" and u.availability) else "-"
                ),
                "Verified Donor": (
                    ("Yes" if (u.profile and u.profile.is_verified_donor) else "No")
                    if u.role == "donor"
                    else "-"
                ),
                "Active": "Yes" if u.is_active else "Deactivated",
                "Joined": u.created_at.strftime("%Y-%m-%d"),
            }
            for u in users
        ]
        return pd.DataFrame(rows)


def toggle_user_active(target_user_id: int, acting_admin_id: int) -> Tuple[bool, str]:
    if target_user_id == acting_admin_id:
        return False, "You cannot deactivate your own administrator account."
    with get_db() as db:
        user = db.query(Users).filter(Users.id == target_user_id).first()
        if not user:
            return False, "User not found."
        user.is_active = not user.is_active
        state = "activated" if user.is_active else "deactivated"
        return True, f"User {user.full_name} {state}."


def list_all_requests() -> List[BloodRequests]:
    with get_db() as db:
        return (
            db.query(BloodRequests)
            .options(joinedload(BloodRequests.hospital))
            .order_by(BloodRequests.created_at.desc())
            .all()
        )


def update_request_status_admin(request_id: int, new_status: str) -> Tuple[bool, str]:
    if new_status not in REQUEST_STATUSES:
        return False, "Invalid request status."
    with get_db() as db:
        req = db.query(BloodRequests).filter(BloodRequests.id == request_id).first()
        if not req:
            return False, "Request not found."
        req.status = new_status
        return True, f"Request #{request_id} status updated to {new_status}."


def list_all_reports() -> List[Reports]:
    with get_db() as db:
        return (
            db.query(Reports)
            .options(joinedload(Reports.blood_request))
            .order_by(Reports.created_at.desc())
            .all()
        )


def resolve_report(
    report_id: int, new_status: str, admin_notes: str = "", clear_flag: bool = False
) -> Tuple[bool, str]:
    if new_status not in {"Open", "Reviewing", "Resolved", "Dismissed"}:
        return False, "Invalid report status."
    with get_db() as db:
        report = (
            db.query(Reports)
            .options(joinedload(Reports.blood_request))
            .filter(Reports.id == report_id)
            .first()
        )
        if not report:
            return False, "Report not found."
        report.status = new_status
        report.admin_notes = (admin_notes or "").strip()[:1000]
        if new_status in {"Resolved", "Dismissed"}:
            report.resolved_at = datetime.now(timezone.utc)
        if clear_flag and report.blood_request:
            report.blood_request.is_flagged_suspicious = False
    return True, f"Report #{report_id} marked {new_status}."
