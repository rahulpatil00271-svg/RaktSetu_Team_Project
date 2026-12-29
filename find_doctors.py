"""FIND NEARBY MEDICAL HELP — Doctors, clinics, hospitals, blood banks & labs discovery."""

import html
import urllib.parse

import folium
import streamlit as st
from streamlit_folium import st_folium

from config import (
    DIRECTORY_DISCLAIMER,
    DISTANCE_FILTERS_KM,
    IMAGES_DIR,
    PROVIDER_CATEGORIES,
)
from modules.authentication import get_current_user
from modules.doctor_finder import query_overpass_providers
from modules.healthcare import add_provider, list_providers
from modules.location import build_osm_directions_url, geocode_place
from modules.profile import get_user_profile
from utils.validators import is_safe_http_url


def _esc(val: object) -> str:
    return html.escape(str(val or ""), quote=True)


def _tel_href(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit() or ch == "+")
    return f"tel:{urllib.parse.quote(digits)}" if len(digits) >= 7 else ""


def _render_provider_card(item: dict, idx: int) -> None:
    is_ver = bool(item.get("is_verified"))
    badge = "Verified Directory Entry" if is_ver else "Publicly Listed (Unverified)"
    badge_bg = "#DCFCE7" if is_ver else "#F1F5F9"
    badge_fg = "#166534" if is_ver else "#475569"
    dist_txt = f"~{item['distance_km']} km" if item.get("distance_km") is not None else item.get("city") or "Area match"
    osm_url = build_osm_directions_url(
        item["name"], item.get("city", ""), item.get("latitude"), item.get("longitude")
    )

    with st.container(border=True):
        c_main, c_actions = st.columns([3.2, 1.4], vertical_alignment="center")
        with c_main:
            st.markdown(
                f"**{_esc(item['name'])}** &nbsp; "
                f"<span style='background:{badge_bg};color:{badge_fg};font-size:0.72rem;font-weight:600;padding:0.15rem 0.5rem;border-radius:6px;'>{badge}</span>",
                unsafe_allow_html=True,
            )
            st.caption(
                f"{item['category']} · {dist_txt} · Source: {item.get('source', 'Directory')}"
            )
            st.write(f"Address: {item.get('address', 'Not listed')}")
            if item.get("phone"):
                st.write(f"Public Phone: {item['phone']}")
            if item.get("notes"):
                st.caption(item["notes"])

        with c_actions:
            st.link_button("Directions", osm_url, use_container_width=True)
            if item.get("phone"):
                tel_url = _tel_href(item["phone"])
                if tel_url:
                    st.link_button("Call Desk", tel_url, use_container_width=True)
            if item.get("website") and is_safe_http_url(item["website"]):
                st.link_button("Website", item["website"], use_container_width=True)
            if item.get("latitude") is not None and item.get("longitude") is not None:
                if st.button("View on Map", key=f"prov_map_{idx}_{item['id']}", use_container_width=True):
                    st.session_state["selected_provider_map"] = item
                    st.rerun()


def render_find_doctors_page() -> None:
    user = get_current_user()
    profile = get_user_profile(user.id) if user else None

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    doc_img = IMAGES_DIR / "cartoon_doctor_discovery.jpg"
    if doc_img.exists():
        c_img.image(str(doc_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">Find Nearby Medical Help</h2>', unsafe_allow_html=True)
        st.caption(
            "Discover general physicians, specialist doctors, hospitals, clinics, blood banks, "
            "diagnostic laboratories, and emergency facilities using free OpenStreetMap data and "
            "verified directory records."
        )

    st.info(DIRECTORY_DISCLAIMER)

    # Search controls
    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.5, 1.3, 1.0, 1.0])
        category = f1.selectbox("Category", options=["All"] + PROVIDER_CATEGORIES, key="fd_cat")
        city_input = f2.text_input(
            "City or Area",
            value=profile.city if profile else "",
            placeholder="e.g. Pune, Mumbai, Delhi",
            key="fd_city",
        )
        radius_km = f3.selectbox(
            "Radius",
            options=DISTANCE_FILTERS_KM,
            index=1,
            format_func=lambda k: f"{k} km",
            key="fd_radius",
        )
        include_osm = f4.checkbox(
            "Include OpenStreetMap",
            value=True,
            help="Queries free public Overpass API when online. Rate limits may apply.",
            key="fd_osm",
        )

        with st.expander("Location Coordinates (Optional — for exact radius sorting)"):
            g1, g2 = st.columns([3, 1])
            geo_q = g1.text_input("Search area with OpenStreetMap", value=city_input, key="fd_geo_q")
            if g2.button("Find Area", use_container_width=True, key="fd_find_area"):
                lat_f, lon_f, msg = geocode_place(geo_q)
                if lat_f is not None and lon_f is not None:
                    st.session_state["fd_lat"] = lat_f
                    st.session_state["fd_lon"] = lon_f
                    st.success(f"{msg} ({lat_f}, {lon_f})")
                else:
                    st.warning(msg)

            c_lat, c_lon = st.columns(2)
            lat_val = c_lat.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=float(st.session_state.get("fd_lat", profile.latitude if (profile and profile.location_consent and profile.latitude) else 0.0)),
                format="%.4f",
                key="fd_lat_in",
            )
            lon_val = c_lon.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=float(st.session_state.get("fd_lon", profile.longitude if (profile and profile.location_consent and profile.longitude) else 0.0)),
                format="%.4f",
                key="fd_lon_in",
            )

        search_clicked = st.button("Search Nearby Medical Help", type="primary", use_container_width=True)

    center_lat = lat_val if (lat_val != 0.0 or lon_val != 0.0) else None
    center_lon = lon_val if (lat_val != 0.0 or lon_val != 0.0) else None

    if search_clicked:
        if include_osm:
            q_lat, q_lon = center_lat, center_lon
            if (q_lat is None or q_lon is None) and city_input.strip():
                q_lat, q_lon, geo_msg = geocode_place(city_input.strip())
                if q_lat is not None and q_lon is not None:
                    st.session_state["fd_lat"] = q_lat
                    st.session_state["fd_lon"] = q_lon
                    center_lat, center_lon = q_lat, q_lon
                else:
                    st.warning(geo_msg)
            if q_lat is not None and q_lon is not None:
                with st.spinner("Querying free OpenStreetMap Overpass directory..."):
                    osm_rows, status_msg = query_overpass_providers(
                        center_lat=q_lat,
                        center_lon=q_lon,
                        radius_km=int(radius_km),
                        category=category,
                        fallback_city=city_input.strip(),
                    )
                st.session_state["fd_osm_results"] = osm_rows
                st.session_state["fd_osm_status"] = status_msg
            else:
                st.session_state["fd_osm_results"] = []
                st.session_state["fd_osm_status"] = (
                    "Enter a city or coordinates to query OpenStreetMap live listings."
                )
        else:
            st.session_state["fd_osm_results"] = []
            st.session_state["fd_osm_status"] = "Showing local RAKTASETU database directory only."

    db_results = list_providers(
        category=category,
        city_filter=city_input.strip(),
        only_verified=False,
        center_lat=center_lat,
        center_lon=center_lon,
        radius_km=int(radius_km) if center_lat is not None else None,
    )
    osm_results = st.session_state.get("fd_osm_results", [])
    if st.session_state.get("fd_osm_status"):
        st.caption(st.session_state["fd_osm_status"])

    # Focused single-provider map preview when user clicks "View on Map"
    focused = st.session_state.get("selected_provider_map")
    if focused and focused.get("latitude") is not None and focused.get("longitude") is not None:
        with st.container(border=True):
            col_t, col_x = st.columns([4, 1])
            col_t.markdown(f"**Map View:** {focused['name']} ({focused['category']})")
            if col_x.button("Close Map", use_container_width=True):
                st.session_state.pop("selected_provider_map", None)
                st.rerun()
            fmap = folium.Map(
                location=[focused["latitude"], focused["longitude"]],
                zoom_start=15,
                tiles="CartoDB positron",
            )
            folium.Marker(
                location=[focused["latitude"], focused["longitude"]],
                tooltip=_esc(focused["name"]),
                popup=folium.Popup(
                    f"<b>{_esc(focused['name'])}</b><br>{_esc(focused['category'])}<br>{_esc(focused.get('address', ''))}",
                    max_width=240,
                ),
                icon=folium.Icon(color="blue", icon="hospital-o", prefix="fa"),
            ).add_to(fmap)
            st_folium(fmap, height=300, use_container_width=True, returned_objects=[])

    tab_all, tab_dir, tab_osm, tab_submit = st.tabs(
        [
            f"All Results ({len(db_results) + len(osm_results)})",
            f"Local Directory ({len(db_results)})",
            f"OpenStreetMap Public ({len(osm_results)})",
            "Submit Provider Listing",
        ]
    )

    with tab_all:
        combined = db_results + osm_results
        if not combined:
            empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
            if empty_img.exists():
                st.image(str(empty_img), width=120)
            st.info(
                "No healthcare providers found yet. Click 'Search Nearby Medical Help' with "
                "OpenStreetMap enabled, or submit a genuine facility in the 'Submit Provider Listing' tab."
            )
        else:
            for i, item in enumerate(combined):
                _render_provider_card(item, i)

    with tab_dir:
        if not db_results:
            st.caption("No local database directory entries match your filters yet.")
        else:
            for i, item in enumerate(db_results):
                _render_provider_card(item, 1000 + i)

    with tab_osm:
        if not osm_results:
            st.caption("Run a search with 'Include OpenStreetMap' enabled to load public listings.")
        else:
            for i, item in enumerate(osm_results):
                _render_provider_card(item, 2000 + i)

    with tab_submit:
        if not user:
            st.info("Please log in to submit a clinic, hospital, doctor, or blood bank for admin verification.")
        else:
            st.caption(
                "Submissions enter as pending until reviewed by an administrator. "
                "Only submit genuine, publicly verifiable healthcare information."
            )
            with st.form("submit_provider_form"):
                s1, s2 = st.columns([2, 1.3])
                p_name = s1.text_input("Provider / Facility Name *")
                p_cat = s2.selectbox("Category *", options=PROVIDER_CATEGORIES)
                s3, s4 = st.columns([2, 1.3])
                p_addr = s3.text_input("Street Address / Area *")
                p_city = s4.text_input("City *", value=city_input or (profile.city if profile else ""))
                s5, s6 = st.columns(2)
                p_phone = s5.text_input("Public Phone Number (optional)")
                p_web = s6.text_input("Website URL (optional, https://...)")
                s7, s8 = st.columns(2)
                p_lat = s7.number_input("Latitude (optional)", min_value=-90.0, max_value=90.0, value=0.0, format="%.4f")
                p_lon = s8.number_input("Longitude (optional)", min_value=-180.0, max_value=180.0, value=0.0, format="%.4f")
                p_notes = st.text_area("Additional Notes (optional)")
                sub_btn = st.form_submit_button("Submit for Admin Verification", type="primary")
            if sub_btn:
                ok, msg = add_provider(
                    name=p_name,
                    category=p_cat,
                    address=p_addr,
                    city=p_city,
                    phone=p_phone,
                    website=p_web,
                    latitude=p_lat if (p_lat != 0.0 or p_lon != 0.0) else None,
                    longitude=p_lon if (p_lat != 0.0 or p_lon != 0.0) else None,
                    submitted_by_user_id=user.id,
                    notes=p_notes,
                    is_verified=False,
                    source="Healthcare Provider Submission" if user.role == "healthcare_provider" else "User Submission",
                )
                st.success(msg) if ok else st.error(msg)
