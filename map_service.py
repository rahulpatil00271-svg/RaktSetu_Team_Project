"""Dedicated Live Donor Map service: database queries, presence states, and Folium builder.

IMPORTANT:
- Periodic database refreshes are NOT continuous GPS tracking.
- Never displays private mobile numbers or exact home addresses in public map popups.
- Never invents travel times, live traffic, donor locations, or fake hospitals.
"""

import html
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import folium
from sqlalchemy.orm import joinedload

from config import (
    DEFAULT_MAP_CENTER,
    LIVE_ACTIVE_MINUTES,
    PRELIMINARY_COMPATIBLE_DONORS,
    RECENTLY_ACTIVE_HOURS,
)
from database.db import get_db
from database.models import BloodRequests, HealthcareProviders, Hospitals, Users
from modules.location import approximate_coords, calculate_distance_km


def _esc(val: object) -> str:
    return html.escape(str(val or ""), quote=True)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def classify_presence(
    availability_status: str,
    discovery_enabled: bool,
    location_consent: bool,
    last_seen_at: Optional[datetime],
) -> str:
    """Return 'Available', 'Recently active', or 'Offline' from explicit consent + timestamp."""
    if not discovery_enabled or not location_consent or availability_status != "Available":
        return "Offline"
    seen = _as_utc(last_seen_at)
    if not seen:
        return "Recently active"
    age = datetime.now(timezone.utc) - seen
    if age <= timedelta(minutes=LIVE_ACTIVE_MINUTES):
        return "Available"
    if age <= timedelta(hours=RECENTLY_ACTIVE_HOURS):
        return "Recently active"
    return "Offline"


def format_last_seen(last_seen_at: Optional[datetime]) -> str:
    seen = _as_utc(last_seen_at)
    if not seen:
        return "Not recently updated"
    delta = datetime.now(timezone.utc) - seen
    mins = int(max(0, delta.total_seconds()) // 60)
    if mins < 1:
        return "Just now"
    if mins < 60:
        return f"{mins} min ago"
    hours = mins // 60
    if hours < 24:
        return f"{hours} hr ago"
    return f"{hours // 24} day(s) ago"


def _privacy_display_name(full_name: str) -> str:
    """Show first name + last initial publicly to protect personal identity."""
    parts = (full_name or "").strip().split()
    if not parts:
        return "Donor"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def query_map_snapshot(
    center_lat: Optional[float],
    center_lon: Optional[float],
    city_filter: str = "",
    radius_km: int = 25,
    blood_group: str = "All",
    available_only: bool = True,
    verified_donors_only: bool = False,
    include_recently_active: bool = True,
    show_emergency_requests: bool = True,
    show_hospitals: bool = True,
    show_blood_banks: bool = True,
    show_doctors: bool = True,
    show_labs: bool = True,
    exclude_user_id: Optional[int] = None,
) -> Dict:
    """Query live SQLite/PostgreSQL snapshot with multi-filter combination."""
    compat_set = (
        set(PRELIMINARY_COMPATIBLE_DONORS.get(blood_group, [blood_group]))
        if blood_group != "All"
        else None
    )
    city_norm = (city_filter or "").strip().lower()

    donors: List[Dict] = []
    requests: List[Dict] = []
    hospitals: List[Dict] = []
    blood_banks: List[Dict] = []
    doctors: List[Dict] = []
    labs: List[Dict] = []
    matching_blood_group_count = 0
    available_live_count = 0

    with get_db() as db:
        donor_rows = (
            db.query(Users)
            .options(joinedload(Users.profile), joinedload(Users.availability))
            .filter(Users.role == "donor", Users.is_active.is_(True))
            .all()
        )
        for u in donor_rows:
            if exclude_user_id and u.id == exclude_user_id:
                continue
            prof = u.profile
            if not prof or not prof.donor_discovery_enabled:
                continue
            avail = u.availability
            avail_status = avail.status if avail else "Available"
            last_seen = avail.last_seen_at if avail else u.updated_at

            presence = classify_presence(
                avail_status,
                bool(prof.donor_discovery_enabled),
                bool(prof.location_consent),
                last_seen,
            )
            if presence == "Offline":
                if available_only or not prof.location_consent:
                    continue
            if presence == "Recently active" and not include_recently_active:
                continue
            if verified_donors_only and not prof.is_verified_donor:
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

            is_match = compat_set is None or prof.blood_group in compat_set
            if presence == "Available":
                available_live_count += 1
            if is_match:
                matching_blood_group_count += 1

            approx_lat, approx_lon = approximate_coords(d_lat, d_lon)
            donors.append(
                {
                    "donor_user_id": u.id,
                    "display_name": _privacy_display_name(u.full_name),
                    "blood_group": prof.blood_group,
                    "location_label": prof.location_label,
                    "city": prof.city,
                    "latitude": approx_lat,
                    "longitude": approx_lon,
                    "distance_km": dist,
                    "presence": presence,
                    "availability_status": avail_status,
                    "last_seen_label": format_last_seen(last_seen),
                    "is_verified_donor": bool(prof.is_verified_donor),
                    "consent_contact_sharing": bool(prof.consent_contact_sharing),
                    "matches_filter": is_match,
                }
            )

        if show_emergency_requests:
            req_rows = (
                db.query(BloodRequests)
                .options(joinedload(BloodRequests.hospital))
                .filter(BloodRequests.status.in_(["Pending", "Donor Found", "Accepted"]))
                .all()
            )
            for r in req_rows:
                if compat_set and r.required_blood_group not in compat_set:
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
                requests.append(
                    {
                        "request_id": r.id,
                        "required_blood_group": r.required_blood_group,
                        "units_required": r.units_required,
                        "hospital_name": r.hospital_name,
                        "hospital_location": r.hospital_location,
                        "city": r.city,
                        "latitude": approx_lat,
                        "longitude": approx_lon,
                        "distance_km": dist,
                        "emergency_priority": r.emergency_priority,
                        "required_date": r.required_date.isoformat(),
                        "status": r.status,
                        "is_verified_by_admin": bool(r.is_verified_by_admin),
                        "hospital_verified": bool(r.hospital and r.hospital.is_verified),
                    }
                )

        if show_hospitals or show_blood_banks:
            fac_rows = db.query(Hospitals).filter(Hospitals.is_verified.is_(True)).all()
            for f in fac_rows:
                ftype = f.facility_type or "Hospital"
                if ftype == "Blood Bank" and not show_blood_banks:
                    continue
                if ftype != "Blood Bank" and not show_hospitals:
                    continue
                dist = calculate_distance_km(center_lat, center_lon, f.latitude, f.longitude)
                if dist is not None:
                    if dist > radius_km:
                        continue
                elif city_norm:
                    if city_norm not in f.city.lower() and city_norm not in f.address_area.lower():
                        continue
                elif center_lat is not None and center_lon is not None:
                    continue
                entry = {
                    "hospital_id": f.id,
                    "name": f.name,
                    "facility_type": ftype,
                    "city": f.city,
                    "address_area": f.address_area,
                    "contact_number": f.contact_number or "Not listed",
                    "latitude": f.latitude,
                    "longitude": f.longitude,
                    "distance_km": dist,
                }
                if ftype == "Blood Bank":
                    blood_banks.append(entry)
                else:
                    hospitals.append(entry)

        if show_doctors or show_labs or show_hospitals or show_blood_banks:
            prov_rows = db.query(HealthcareProviders).all()
            for p in prov_rows:
                cat = p.category or "Clinic"
                if cat in {"General Physician", "Specialist Doctor", "Clinic"} and not show_doctors:
                    continue
                if cat == "Diagnostic Laboratory" and not show_labs:
                    continue
                if cat == "Blood Bank" and not show_blood_banks:
                    continue
                if cat in {"Hospital", "Emergency Facility"} and not show_hospitals:
                    continue
                dist = calculate_distance_km(center_lat, center_lon, p.latitude, p.longitude)
                if dist is not None:
                    if dist > radius_km:
                        continue
                elif city_norm:
                    if city_norm not in p.city.lower() and city_norm not in p.address.lower():
                        continue
                elif center_lat is not None and center_lon is not None:
                    continue
                item = {
                    "provider_id": p.id,
                    "name": p.name,
                    "category": cat,
                    "city": p.city,
                    "address_area": p.address,
                    "contact_number": p.phone or "Not listed",
                    "website": p.website or "",
                    "source": p.source,
                    "is_verified": bool(p.is_verified),
                    "latitude": p.latitude,
                    "longitude": p.longitude,
                    "distance_km": dist,
                }
                if cat == "Diagnostic Laboratory":
                    labs.append(item)
                elif cat in {"General Physician", "Specialist Doctor", "Clinic"}:
                    doctors.append(item)
                elif cat == "Blood Bank":
                    blood_banks.append({**item, "facility_type": "Blood Bank"})
                else:
                    hospitals.append({**item, "facility_type": cat})

    donors.sort(
        key=lambda x: (
            0 if x["presence"] == "Available" else 1,
            0 if x["distance_km"] is not None else 1,
            x["distance_km"] if x["distance_km"] is not None else 9999.0,
        )
    )
    requests.sort(
        key=lambda x: (0 if x["distance_km"] is not None else 1, x["distance_km"] or 9999.0)
    )

    return {
        "donors": donors,
        "requests": requests,
        "hospitals": hospitals,
        "blood_banks": blood_banks,
        "doctors": doctors,
        "labs": labs,
        "refreshed_at": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        "stats": {
            "total_donors_in_radius": len(donors),
            "available_live_donors": available_live_count,
            "matching_blood_group_donors": matching_blood_group_count,
            "active_requests_nearby": len(requests),
            "verified_hospitals_nearby": len(hospitals),
            "verified_blood_banks_nearby": len(blood_banks),
            "doctors_nearby": len(doctors),
            "labs_nearby": len(labs),
        },
    }


def render_google_style_map(
    center_lat: Optional[float],
    center_lon: Optional[float],
    radius_km: int,
    center_label: str,
    snapshot: Dict,
) -> folium.Map:
    """Build a crisp Folium map resembling Google Maps with color-coded markers + legend.

    Colors:
      - Green: Available live donor
      - Orange: Recently active donor
      - Red: Active blood request
      - Blue: Verified Hospital / Blood Bank
      - Dark Navy: Current user approximate location
    """
    lat = center_lat if center_lat is not None else DEFAULT_MAP_CENTER[0]
    lon = center_lon if center_lon is not None else DEFAULT_MAP_CENTER[1]

    fmap = folium.Map(
        location=[lat, lon],
        zoom_start=13 if radius_km <= 5 else (12 if radius_km <= 10 else (11 if radius_km <= 25 else 10)),
        tiles="CartoDB positron",
        control_scale=True,
    )
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(fmap)

    if center_lat is not None and center_lon is not None:
        folium.Circle(
            location=[lat, lon],
            radius=radius_km * 1000,
            color="#0F172A",
            weight=1.8,
            dash_array="6,6",
            fill=True,
            fill_color="#0F172A",
            fill_opacity=0.04,
            tooltip=f"Search radius: {radius_km} km",
        ).add_to(fmap)
        folium.Marker(
            location=[lat, lon],
            tooltip=f"Your Approximate Location ({_esc(center_label)})",
            popup=folium.Popup(
                f"<b>You are centered here</b><br>{_esc(center_label)}<br>Radius: {int(radius_km)} km",
                max_width=240,
            ),
            icon=folium.Icon(color="black", icon="user", prefix="fa"),
        ).add_to(fmap)

    donor_layer = folium.FeatureGroup(name="Consenting Donors")
    for d in snapshot["donors"]:
        if d["latitude"] is None or d["longitude"] is None:
            continue
        is_live = d["presence"] == "Available"
        marker_color = "green" if is_live else "orange"
        dist_txt = f"~{d['distance_km']} km" if d["distance_km"] is not None else "City match"
        ver_txt = "Verified Donor" if d["is_verified_donor"] else "Unverified"
        consent_txt = (
            "Contact available after request acceptance"
            if d["consent_contact_sharing"]
            else "Contact kept private"
        )
        folium.Marker(
            location=[d["latitude"], d["longitude"]],
            tooltip=f"{_esc(d['display_name'])} ({_esc(d['blood_group'])}) · {_esc(d['presence'])} · {dist_txt}",
            popup=folium.Popup(
                f"<div style='font-family:sans-serif;font-size:12px;line-height:1.45;'>"
                f"<b>{_esc(d['display_name'])}</b> · <span style='color:#DC2626;font-weight:700;'>{_esc(d['blood_group'])}</span><br>"
                f"Status: <b>{_esc(d['presence'])}</b><br>"
                f"Approx. Distance: {_esc(dist_txt)}<br>"
                f"Last Updated: {_esc(d['last_seen_label'])}<br>"
                f"Verification: {_esc(ver_txt)}<br>"
                f"<small style='color:#64748B;'>{_esc(consent_txt)}. Exact address hidden.</small>"
                f"</div>",
                max_width=250,
            ),
            icon=folium.Icon(color=marker_color, icon="tint", prefix="fa"),
        ).add_to(donor_layer)
    donor_layer.add_to(fmap)

    req_layer = folium.FeatureGroup(name="Blood Requests")
    for r in snapshot["requests"]:
        if r["latitude"] is None or r["longitude"] is None:
            continue
        dist_txt = f"~{r['distance_km']} km" if r["distance_km"] is not None else "City match"
        ver_note = " · Admin Verified" if r["is_verified_by_admin"] else ""
        folium.Marker(
            location=[r["latitude"], r["longitude"]],
            tooltip=f"{_esc(r['required_blood_group'])} Request · {_esc(r['hospital_name'])} ({dist_txt})",
            popup=folium.Popup(
                f"<div style='font-family:sans-serif;font-size:12px;line-height:1.45;'>"
                f"<b style='color:#DC2626;'>{_esc(r['required_blood_group'])} Request</b> ({_esc(r['emergency_priority'])}){ver_note}<br>"
                f"Units: {int(r['units_required'])}<br>"
                f"Hospital: {_esc(r['hospital_name'])}<br>"
                f"Approx. Distance: {_esc(dist_txt)}<br>"
                f"Needed By: {_esc(r['required_date'])}<br>"
                f"Status: {_esc(r['status'])}</div>",
                max_width=250,
            ),
            icon=folium.Icon(color="red", icon="exclamation-circle", prefix="fa"),
        ).add_to(req_layer)
    req_layer.add_to(fmap)

    hosp_layer = folium.FeatureGroup(name="Hospitals & Blood Banks")
    for fac in snapshot["hospitals"] + snapshot["blood_banks"]:
        if fac["latitude"] is None or fac["longitude"] is None:
            continue
        dist_txt = f"~{fac['distance_km']} km" if fac["distance_km"] is not None else fac["city"]
        ftype = fac.get("facility_type", "Hospital")
        is_bb = ftype == "Blood Bank"
        ver_lbl = "Verified" if fac.get("is_verified", True) else "Unverified directory entry"
        src_lbl = fac.get("source", "RAKTASETU Hospital Registry")
        folium.Marker(
            location=[fac["latitude"], fac["longitude"]],
            tooltip=f"{_esc(ftype)}: {_esc(fac['name'])}",
            popup=folium.Popup(
                f"<div style='font-family:sans-serif;font-size:12px;line-height:1.45;'>"
                f"<b>{_esc(fac['name'])}</b><br>"
                f"Type: {_esc(ftype)} ({_esc(ver_lbl)})<br>"
                f"Area: {_esc(fac['address_area'])}, {_esc(fac['city'])}<br>"
                f"Desk: {_esc(fac['contact_number'])}<br>"
                f"Source: {_esc(src_lbl)}<br>"
                f"Approx. Distance: {_esc(dist_txt)}</div>",
                max_width=260,
            ),
            icon=folium.Icon(
                color="darkblue" if is_bb else "blue",
                icon="medkit" if is_bb else "hospital-o",
                prefix="fa",
            ),
        ).add_to(hosp_layer)
    hosp_layer.add_to(fmap)

    doc_layer = folium.FeatureGroup(name="Doctors & Clinics")
    for doc in snapshot.get("doctors", []):
        if doc["latitude"] is None or doc["longitude"] is None:
            continue
        dist_txt = f"~{doc['distance_km']} km" if doc["distance_km"] is not None else doc["city"]
        ver_lbl = "Verified" if doc["is_verified"] else "Unverified directory entry"
        folium.Marker(
            location=[doc["latitude"], doc["longitude"]],
            tooltip=f"{_esc(doc['category'])}: {_esc(doc['name'])}",
            popup=folium.Popup(
                f"<div style='font-family:sans-serif;font-size:12px;line-height:1.45;'>"
                f"<b>{_esc(doc['name'])}</b><br>"
                f"Category: {_esc(doc['category'])} ({_esc(ver_lbl)})<br>"
                f"Address: {_esc(doc['address_area'])}, {_esc(doc['city'])}<br>"
                f"Phone: {_esc(doc['contact_number'])}<br>"
                f"Source: {_esc(doc['source'])}<br>"
                f"Approx. Distance: {_esc(dist_txt)}</div>",
                max_width=260,
            ),
            icon=folium.Icon(color="purple", icon="user-md", prefix="fa"),
        ).add_to(doc_layer)
    doc_layer.add_to(fmap)

    lab_layer = folium.FeatureGroup(name="Diagnostic Laboratories")
    for lab in snapshot.get("labs", []):
        if lab["latitude"] is None or lab["longitude"] is None:
            continue
        dist_txt = f"~{lab['distance_km']} km" if lab["distance_km"] is not None else lab["city"]
        ver_lbl = "Verified" if lab["is_verified"] else "Unverified directory entry"
        folium.Marker(
            location=[lab["latitude"], lab["longitude"]],
            tooltip=f"Diagnostic Lab: {_esc(lab['name'])}",
            popup=folium.Popup(
                f"<div style='font-family:sans-serif;font-size:12px;line-height:1.45;'>"
                f"<b>{_esc(lab['name'])}</b><br>"
                f"Category: Diagnostic Laboratory ({_esc(ver_lbl)})<br>"
                f"Address: {_esc(lab['address_area'])}, {_esc(lab['city'])}<br>"
                f"Phone: {_esc(lab['contact_number'])}<br>"
                f"Source: {_esc(lab['source'])}<br>"
                f"Approx. Distance: {_esc(dist_txt)}</div>",
                max_width=260,
            ),
            icon=folium.Icon(color="cadetblue", icon="flask", prefix="fa"),
        ).add_to(lab_layer)
    lab_layer.add_to(fmap)

    folium.LayerControl(collapsed=True).add_to(fmap)

    legend_html = """
    <div style="
      position: fixed; bottom: 18px; left: 18px; z-index: 9999;
      background: rgba(255,255,255,0.97); border: 1px solid #E2E8F0;
      border-radius: 10px; padding: 10px 13px; font-family: 'DM Sans', sans-serif;
      font-size: 11px; color: #0F172A; box-shadow: 0 4px 12px rgba(15,23,42,0.08);
      line-height: 1.65;">
      <div style="font-weight:700;margin-bottom:3px;">Unified Map Legend</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#16A34A;margin-right:6px;"></span>Available donor (live)</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#F97316;margin-right:6px;"></span>Recently active donor</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#DC2626;margin-right:6px;"></span>Blood request</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#2563EB;margin-right:6px;"></span>Hospital / Blood bank</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#9333EA;margin-right:6px;"></span>Doctor / Clinic</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#0E7490;margin-right:6px;"></span>Diagnostic laboratory</div>
      <div><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#0F172A;margin-right:6px;"></span>Your approx. location</div>
    </div>
    """
    fmap.get_root().html.add_child(folium.Element(legend_html))
    return fmap
