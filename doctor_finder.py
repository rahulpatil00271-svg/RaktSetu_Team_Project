"""Free OpenStreetMap Overpass API discovery for nearby doctors, clinics, hospitals, blood banks, and labs.

IMPORTANT:
- Uses free public Overpass API (no paid Google Maps API required).
- Free public endpoints have rate limits and require internet access.
- NEVER invents doctor names, phone numbers, ratings, consultation availability, or opening hours.
- Clearly marks Overpass results as 'OpenStreetMap (Unverified Directory Entry)'.
"""

from typing import Dict, List, Optional, Tuple

from config import OVERPASS_API_URL
from modules.location import calculate_distance_km
from utils.validators import is_safe_http_url

try:
    import requests
except ImportError:
    requests = None

# Map RAKTASETU provider categories to honest OpenStreetMap Overpass tag queries.
_CATEGORY_TAGS: Dict[str, List[Tuple[str, str]]] = {
    "General Physician": [("amenity", "doctors")],
    "Specialist Doctor": [("amenity", "doctors"), ("healthcare", "doctor")],
    "Hospital": [("amenity", "hospital")],
    "Clinic": [("amenity", "clinic")],
    "Blood Bank": [("healthcare", "blood_bank"), ("amenity", "blood_bank")],
    "Diagnostic Laboratory": [("healthcare", "laboratory")],
    "Emergency Facility": [("amenity", "hospital")],
}


def _classify_osm_tags(tags: Dict[str, str], requested_category: str) -> str:
    amenity = (tags.get("amenity") or "").lower()
    healthcare = (tags.get("healthcare") or "").lower()
    if healthcare == "blood_bank" or amenity == "blood_bank":
        return "Blood Bank"
    if healthcare == "laboratory":
        return "Diagnostic Laboratory"
    if amenity == "hospital":
        if (tags.get("emergency") or "").lower() == "yes" and requested_category == "Emergency Facility":
            return "Emergency Facility"
        return "Hospital"
    if amenity == "clinic":
        return "Clinic"
    if amenity == "doctors" or healthcare == "doctor":
        return "Specialist Doctor" if tags.get("healthcare:speciality") else "General Physician"
    return requested_category if requested_category != "All" else "Clinic"


def _build_address(tags: Dict[str, str], fallback_city: str) -> str:
    parts = [
        tags.get("addr:housenumber", ""),
        tags.get("addr:street", ""),
        tags.get("addr:suburb", ""),
        tags.get("addr:city", fallback_city),
        tags.get("addr:postcode", ""),
    ]
    cleaned = ", ".join(p.strip() for p in parts if p and p.strip())
    return cleaned or (fallback_city or "Address not listed in OpenStreetMap")


def query_overpass_providers(
    center_lat: float,
    center_lon: float,
    radius_km: int = 10,
    category: str = "All",
    fallback_city: str = "",
    timeout_sec: int = 12,
    max_results: int = 35,
) -> Tuple[List[Dict], str]:
    """Query free OpenStreetMap Overpass API. Returns (results, status_message)."""
    if requests is None:
        return [], "The 'requests' package is not installed. Run: pip install -r requirements.txt"

    radius_m = int(max(1, min(int(radius_km), 50)) * 1000)
    if category == "All":
        tag_pairs = [
            ("amenity", "hospital"),
            ("amenity", "clinic"),
            ("amenity", "doctors"),
            ("healthcare", "blood_bank"),
            ("healthcare", "laboratory"),
        ]
    else:
        tag_pairs = _CATEGORY_TAGS.get(category, [("amenity", "hospital")])

    clauses = []
    for k, v in tag_pairs:
        extra = '["emergency"="yes"]' if category == "Emergency Facility" and v == "hospital" else ""
        clauses.append(f'node["{k}"="{v}"]{extra}(around:{radius_m},{center_lat:.5f},{center_lon:.5f});')
        clauses.append(f'way["{k}"="{v}"]{extra}(around:{radius_m},{center_lat:.5f},{center_lon:.5f});')

    overpass_ql = f"[out:json][timeout:{timeout_sec}];({''.join(clauses)});out center {max_results};"

    try:
        resp = requests.post(
            OVERPASS_API_URL,
            data={"data": overpass_ql},
            headers={"User-Agent": "RAKTASETU-LocalHealthcareApp/1.0"},
            timeout=timeout_sec + 3,
        )
        if resp.status_code == 429:
            return [], "OpenStreetMap Overpass rate limit reached. Wait a moment or use verified local directory results."
        if resp.status_code != 200:
            return [], f"OpenStreetMap Overpass returned HTTP {resp.status_code}. Showing local directory records only."
        payload = resp.json()
    except Exception:
        return (
            [],
            "Could not reach the free OpenStreetMap Overpass API (offline or rate-limited). "
            "Showing local database directory entries only.",
        )

    results: List[Dict] = []
    seen = set()
    for elem in payload.get("elements", []):
        tags = elem.get("tags") or {}
        name = (tags.get("name") or "").strip()
        if not name:
            # Never invent unnamed provider placeholders.
            continue
        lat = elem.get("lat")
        lon = elem.get("lon")
        if lat is None or lon is None:
            center = elem.get("center") or {}
            lat = center.get("lat")
            lon = center.get("lon")
        if lat is None or lon is None:
            continue

        dedup_key = (name.lower(), round(float(lat), 4), round(float(lon), 4))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        raw_phone = (tags.get("phone") or tags.get("contact:phone") or "").strip()
        raw_web = (tags.get("website") or tags.get("contact:website") or "").strip()
        safe_web = raw_web if is_safe_http_url(raw_web) else ""

        dist = calculate_distance_km(center_lat, center_lon, float(lat), float(lon))
        results.append(
            {
                "id": f"osm_{elem.get('id')}",
                "name": name,
                "category": _classify_osm_tags(tags, category),
                "address": _build_address(tags, fallback_city),
                "city": (tags.get("addr:city") or fallback_city or "").strip(),
                "latitude": round(float(lat), 5),
                "longitude": round(float(lon), 5),
                "phone": raw_phone or None,
                "website": safe_web or None,
                "distance_km": dist,
                "source": "OpenStreetMap Overpass API",
                "is_verified": False,
                "notes": (
                    f"Speciality: {tags['healthcare:speciality']}"
                    if tags.get("healthcare:speciality")
                    else "Publicly listed on OpenStreetMap (unverified)."
                ),
            }
        )

    results.sort(key=lambda item: item["distance_km"] if item["distance_km"] is not None else 9999.0)
    return results[:max_results], f"Retrieved {len(results[:max_results])} public listing(s) from OpenStreetMap."
