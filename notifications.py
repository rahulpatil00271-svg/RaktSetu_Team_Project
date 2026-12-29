"""In-app notification center with structured hooks for future Email/SMS providers."""

from typing import Dict, List, Optional

from database.db import get_db
from database.models import BloodRequests, Notifications


def dispatch_external_alert(
    channel: str, recipient_user_id: int, title: str, message: str
) -> bool:
    """Extension hook for future Email/SMS integrations (no paid APIs in v1).

    In the local v1 release, alerts are persisted in SQLite as in-app notifications.
    """
    _ = (channel, recipient_user_id, title, message)
    return False


def create_match_notifications(
    blood_request: BloodRequests, matched_donors: List[Dict]
) -> int:
    """Create in-app notifications for preliminary donor matches who opted in."""
    created_count = 0
    with get_db() as db:
        for donor in matched_donors:
            if not donor.get("notify_in_app", True):
                continue
            dist_note = (
                f" (~{donor['distance_km']} km approx.)"
                if donor.get("distance_km") is not None
                else f" ({blood_request.city} area)"
            )
            notif = Notifications(
                user_id=donor["donor_user_id"],
                request_id=blood_request.id,
                category="match_alert",
                title=(
                    f"{blood_request.emergency_priority} Request: "
                    f"{blood_request.required_blood_group} needed"
                ),
                message=(
                    f"{blood_request.units_required} unit(s) requested at "
                    f"{blood_request.hospital_name}{dist_note}. "
                    "Preliminary discovery match only—hospital confirmation required."
                ),
                required_blood_group=blood_request.required_blood_group,
                approximate_location=f"{blood_request.hospital_location}, {blood_request.city}",
                emergency_priority=blood_request.emergency_priority,
                required_date_str=blood_request.required_date.isoformat(),
                is_read=False,
                delivery_channel="in_app",
            )
            db.add(notif)
            created_count += 1
    return created_count


def create_user_notification(
    user_id: int,
    title: str,
    message: str,
    category: str = "request_update",
    request_id: Optional[int] = None,
    required_blood_group: Optional[str] = None,
    approximate_location: Optional[str] = None,
    emergency_priority: Optional[str] = None,
    required_date_str: Optional[str] = None,
) -> None:
    """Persist a single in-app update notification for a patient, donor, or admin."""
    with get_db() as db:
        db.add(
            Notifications(
                user_id=user_id,
                request_id=request_id,
                category=category,
                title=title,
                message=message,
                required_blood_group=required_blood_group,
                approximate_location=approximate_location,
                emergency_priority=emergency_priority,
                required_date_str=required_date_str,
                is_read=False,
                delivery_channel="in_app",
            )
        )


def list_notifications(user_id: int) -> List[Notifications]:
    with get_db() as db:
        return (
            db.query(Notifications)
            .filter(Notifications.user_id == user_id)
            .order_by(Notifications.created_at.desc())
            .all()
        )


def get_unread_count(user_id: int) -> int:
    with get_db() as db:
        return (
            db.query(Notifications)
            .filter(Notifications.user_id == user_id, Notifications.is_read.is_(False))
            .count()
        )


def mark_notification_read(notification_id: int, user_id: int) -> None:
    with get_db() as db:
        row = (
            db.query(Notifications)
            .filter(
                Notifications.id == notification_id,
                Notifications.user_id == user_id,
            )
            .first()
        )
        if row:
            row.is_read = True


def mark_all_read(user_id: int) -> None:
    with get_db() as db:
        db.query(Notifications).filter(
            Notifications.user_id == user_id, Notifications.is_read.is_(False)
        ).update({"is_read": True})
