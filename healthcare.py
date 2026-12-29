"""Healthcare provider directory CRUD & unified verification service (database-backed)."""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from config import PROVIDER_CATEGORIES
from database.db import get_db
from database.models import HealthcareProviders
from modules.location import calculate_distance_km
from utils.validators import is_safe_http_url, validate_coordinates


def list_providers(
    category: str = "All",
    city_filter: str = "",
    only_verified: bool = False,
    center_lat: Optional[float] = None,
    center_lon: Optional[float] = None,
    radius_km: Optional[int] = None,
) -> List[Dict]:
    """Return HealthcareProviders rows from the database with optional distance/city filtering."""
    city_norm = (city_filter or "").strip().lower()
    with get_db() as db:
        q = db.query(HealthcareProviders)
        if only_verified:
            q = q.filter(HealthcareProviders.is_verified.is_(True))
        if category and category != "All":
            q = q.filter(HealthcareProviders.category == category)
        rows = q.order_by(HealthcareProviders.is_verified.desc(), HealthcareProviders.name.asc()).all()

    out: List[Dict] = []
    for row in rows:
        dist = calculate_distance_km(center_lat, center_lon, row.latitude, row.longitude)
        if radius_km is not None and dist is not None:
            if dist > radius_km:
                continue
        elif city_norm and city_norm not in row.city.lower() and city_norm not in row.address.lower():
            continue
        elif radius_km is not None and center_lat is not None and center_lon is not None and dist is None:
            # If user is searching strictly by coordinates, still include same-city matches
            if not city_norm or city_norm not in row.city.lower():
                continue

        out.append(
            {
                "id": f"db_{row.id}",
                "db_id": row.id,
                "name": row.name,
                "category": row.category,
                "address": row.address,
                "city": row.city,
                "latitude": row.latitude,
                "longitude": row.longitude,
                "phone": row.phone,
                "website": row.website if row.website and is_safe_http_url(row.website) else None,
                "distance_km": dist,
                "source": row.source,
                "is_verified": bool(row.is_verified),
                "notes": row.notes or "",
            }
        )
    out.sort(key=lambda item: (not item["is_verified"], item["distance_km"] if item["distance_km"] is not None else 9999.0))
    return out


def add_provider(
    name: str,
    category: str,
    address: str,
    city: str,
    phone: str = "",
    website: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    submitted_by_user_id: Optional[int] = None,
    notes: str = "",
    is_verified: bool = False,
    source: str = "RAKTASETU Directory Submission",
) -> Tuple[bool, str]:
    if len((name or "").strip()) < 2 or len((city or "").strip()) < 2:
        return False, "Provider name and city are required."
    if category not in PROVIDER_CATEGORIES:
        return False, "Please select a valid healthcare category."
    clean_web = (website or "").strip()
    if clean_web and not is_safe_http_url(clean_web):
        return False, "Website URL must start with http:// or https://."
    ok_coord, coord_msg = validate_coordinates(latitude, longitude)
    if not ok_coord:
        return False, coord_msg

    with get_db() as db:
        db.add(
            HealthcareProviders(
                name=name.strip()[:180],
                category=category,
                address=(address or city).strip()[:260],
                city=city.strip()[:100],
                latitude=float(latitude) if latitude is not None else None,
                longitude=float(longitude) if longitude is not None else None,
                phone=(phone or "").strip()[:40] or None,
                website=clean_web[:240] or None,
                source=(source or "RAKTASETU Directory Submission").strip()[:60],
                is_verified=bool(is_verified),
                verified_by_admin_id=submitted_by_user_id if is_verified else None,
                verified_at=datetime.now(timezone.utc) if is_verified else None,
                submitted_by_user_id=submitted_by_user_id,
                notes=(notes or "").strip()[:600] or None,
            )
        )
    return True, f"{category} added ({'verified' if is_verified else 'pending admin verification'})."


def set_provider_verification(provider_id: int, admin_user_id: int, verified: bool) -> Tuple[bool, str]:
    with get_db() as db:
        row = db.query(HealthcareProviders).filter(HealthcareProviders.id == provider_id).first()
        if not row:
            return False, "Healthcare provider record not found."
        row.is_verified = bool(verified)
        row.verified_by_admin_id = admin_user_id if verified else None
        row.verified_at = datetime.now(timezone.utc) if verified else None
    return True, f"Provider {'verified' if verified else 'marked unverified'}."


def delete_provider(provider_id: int) -> Tuple[bool, str]:
    with get_db() as db:
        row = db.query(HealthcareProviders).filter(HealthcareProviders.id == provider_id).first()
        if not row:
            return False, "Healthcare provider record not found."
        db.delete(row)
    return True, "Provider record removed from directory."
