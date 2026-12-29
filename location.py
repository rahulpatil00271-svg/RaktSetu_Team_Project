"""Location helpers, Geopy distance calculations, and Folium interactive maps."""

from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import folium
from geopy.distance import geodesic
from geopy.exc import GeocoderServiceError, GeocoderTimedOut
from geopy.geocoders import Nominatim

from config import DEFAULT_MAP_CENTER, PUBLIC_COORD_DECIMALS


def calculate_distance_km(
    lat1: Optional[float],
    lon1: Optional[float],
    lat2: Optional[float],
    lon2: Optional[float],
) -> Optional[float]:
    """Return approximate geodesic distance in km using Geopy, or None if unavailable."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    try:
        return round(float(geodesic((lat1, lon1), (lat2, lon2)).kilometers), 1)
    except (ValueError, TypeError):
        return None


def approximate_coords(
    lat: Optional[float], lon: Optional[float]
) -> Tuple[Optional[float], Optional[float]]:
    """Round coordinates so public maps never expose exact residential addresses."""
    if lat is None or lon is None:
        return None, None
    return round(float(lat), PUBLIC_COORD_DECIMALS), round(float(lon), PUBLIC_COORD_DECIMALS)


def geocode_place(place_query: str) -> Tuple[Optional[float], Optional[float], str]:
    """Optional free OpenStreetMap Nominatim lookup with graceful offline fallback."""
    query = (place_query or "").strip()
    if not query:
        return None, None, "Enter a location name to look up coordinates."
    try:
        geolocator = Nominatim(user_agent="raktasetu_local_app", timeout=5)
        result = geolocator.geocode(query)
        if result:
            return round(result.latitude, 4), round(result.longitude, 4), (
                f"Found approximate location: {result.address}"
            )
        return (
            None,
            None,
            "No exact match found. You can enter approximate latitude and longitude manually.",
        )
    except (GeocoderTimedOut, GeocoderServiceError, Exception):
        return (
            None,
            None,
            "OpenStreetMap geocoding is currently unreachable (offline or rate-limited). "
            "Please enter approximate latitude and longitude manually.",
        )


def build_osm_directions_url(
    hospital_name: str, city: str, lat: Optional[float], lon: Optional[float]
) -> str:
    """Build an external OpenStreetMap search/directions link (no paid API key)."""
    if lat is not None and lon is not None:
        return f"https://www.openstreetmap.org/directions?route=%3B{lat:.5f}%2C{lon:.5f}"
    query = quote(f"{hospital_name}, {city}".strip(", "))
    return f"https://www.openstreetmap.org/search?query={query}"


def build_matching_map(
    center_lat: Optional[float],
    center_lon: Optional[float],
    radius_km: int,
    hospital_label: str,
    donors: List[Dict],
    requests_list: Optional[List[Dict]] = None,
    hospitals_list: Optional[List[Dict]] = None,
) -> folium.Map:
    """Build an interactive Folium map with distinct markers for donors, requests & hospitals.

    Uses OpenStreetMap-compatible CartoDB Positron clean light map tiles by default
    (zero paid API keys). Displays approximate donor locations only for privacy.
    Never invents ETAs or live traffic.
    """
    lat = center_lat if center_lat is not None else DEFAULT_MAP_CENTER[0]
    lon = center_lon if center_lon is not None else DEFAULT_MAP_CENTER[1]

    fmap = folium.Map(
        location=[lat, lon],
        zoom_start=12 if radius_km <= 10 else (11 if radius_km <= 25 else 10),
        tiles="CartoDB positron",
        control_scale=True,
    )
    # Also offer classic OpenStreetMap layer toggle
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap Standard").add_to(fmap)

    if center_lat is not None and center_lon is not None:
        folium.Circle(
            location=[lat, lon],
            radius=radius_km * 1000,
            color="#DC2626",
            weight=2,
            dash_array="6,6",
            fill=True,
            fill_color="#DC2626",
            fill_opacity=0.06,
            tooltip=f"Search radius: {radius_km} km",
        ).add_to(fmap)

        folium.Marker(
            location=[lat, lon],
            tooltip=f"Your Center / Search Area: {hospital_label}",
            popup=folium.Popup(
                f"<b>{hospital_label}</b><br>Radius filter: {radius_km} km<br>"
                "<small>Approximate location center.</small>",
                max_width=240,
            ),
            icon=folium.Icon(color="darkred", icon="crosshairs", prefix="fa"),
        ).add_to(fmap)

    donor_group = folium.FeatureGroup(name="Consenting Available Donors")
    for donor in donors:
        d_lat, d_lon = approximate_coords(donor.get("latitude"), donor.get("longitude"))
        if d_lat is None or d_lon is None:
            continue
        dist_text = (
            f"~{donor['distance_km']} km away"
            if donor.get("distance_km") is not None
            else "City match (no approx. coordinates)"
        )
        matched = donor.get("matches_filter", True)
        color = "#0F172A" if matched else "#64748B"
        folium.CircleMarker(
            location=[d_lat, d_lon],
            radius=10 if matched else 7,
            color=color,
            weight=2,
            fill=True,
            fill_color=color,
            fill_opacity=0.85 if matched else 0.45,
            tooltip=f"Donor ({donor.get('blood_group', '?')}) · {dist_text}",
            popup=folium.Popup(
                f"<b>Preliminary Donor</b><br>"
                f"Blood Group: <b>{donor.get('blood_group', 'N/A')}</b><br>"
                f"Area: {donor.get('location_label', 'Approximate area')}<br>"
                f"Approx. Distance: {dist_text}<br>"
                f"<small>Exact home address hidden for privacy.</small>",
                max_width=240,
            ),
        ).add_to(donor_group)
    donor_group.add_to(fmap)

    if requests_list:
        req_group = folium.FeatureGroup(name="Active Blood Requests")
        for req in requests_list:
            r_lat, r_lon = approximate_coords(req.get("latitude"), req.get("longitude"))
            if r_lat is None or r_lon is None:
                continue
            dist_text = (
                f"~{req['distance_km']} km away"
                if req.get("distance_km") is not None
                else "Same city / distance unavailable"
            )
            verified_txt = " · Admin Verified" if req.get("is_verified_by_admin") else ""
            folium.Marker(
                location=[r_lat, r_lon],
                tooltip=(
                    f"{req.get('required_blood_group')} needed · "
                    f"{req.get('hospital_name')} ({dist_text})"
                ),
                popup=folium.Popup(
                    f"<b>{req.get('required_blood_group')} Blood Request</b> "
                    f"({req.get('emergency_priority')}){verified_txt}<br>"
                    f"Hospital: {req.get('hospital_name')}<br>"
                    f"Area: {req.get('hospital_location')}, {req.get('city')}<br>"
                    f"Approx. Distance: {dist_text}<br>"
                    f"Required Date: {req.get('required_date')}",
                    max_width=260,
                ),
                icon=folium.Icon(color="red", icon="tint", prefix="fa"),
            ).add_to(req_group)
        req_group.add_to(fmap)

    if hospitals_list:
        hosp_group = folium.FeatureGroup(name="Verified Hospitals")
        for h in hospitals_list:
            h_lat, h_lon = h.get("latitude"), h.get("longitude")
            if h_lat is None or h_lon is None:
                continue
            dist_text = (
                f"~{h['distance_km']} km away"
                if h.get("distance_km") is not None
                else h.get("city", "")
            )
            folium.Marker(
                location=[h_lat, h_lon],
                tooltip=f"Verified Hospital: {h.get('name')}",
                popup=folium.Popup(
                    f"<b>{h.get('name')}</b> (Verified)<br>"
                    f"Area: {h.get('address_area')}, {h.get('city')}<br>"
                    f"Desk: {h.get('contact_number')}<br>"
                    f"Approx. Distance: {dist_text}",
                    max_width=250,
                ),
                icon=folium.Icon(color="cadetblue", icon="hospital-o", prefix="fa"),
            ).add_to(hosp_group)
        hosp_group.add_to(fmap)

    folium.LayerControl(collapsed=True).add_to(fmap)
    return fmap
