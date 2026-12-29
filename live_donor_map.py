"""Major Upgraded Live Donor Map page with Google-Maps-style sidebar filters & auto-refresh."""

import streamlit as st
from streamlit_folium import st_folium

from config import (
    BLOOD_GROUPS,
    DISTANCE_FILTERS_KM,
    IMAGES_DIR,
    LOCATION_PRIVACY_NOTE,
    MAP_AUTO_REFRESH_SECONDS,
    MEDICAL_DISCLAIMER,
)
from modules.authentication import require_auth
from modules.location import build_osm_directions_url, geocode_place
from modules.map_service import query_map_snapshot, render_google_style_map
from modules.profile import get_user_profile


def _render_live_map_body(
    user_id: int,
    user_role: str,
    center_lat,
    center_lon,
    center_label: str,
    city_filter: str,
    radius_km: int,
    bg_filter: str,
    available_only: bool,
    verified_only: bool,
    include_recent: bool,
    show_requests: bool,
    show_hospitals: bool,
    show_blood_banks: bool,
    show_doctors: bool = True,
    show_labs: bool = True,
) -> None:
    """Isolated refreshable map section (uses st.fragment when supported)."""
    snapshot = query_map_snapshot(
        center_lat=center_lat,
        center_lon=center_lon,
        city_filter=city_filter,
        radius_km=radius_km,
        blood_group=bg_filter,
        available_only=available_only,
        verified_donors_only=verified_only,
        include_recently_active=include_recent,
        show_emergency_requests=show_requests,
        show_hospitals=show_hospitals,
        show_blood_banks=show_blood_banks,
        show_doctors=show_doctors,
        show_labs=show_labs,
        exclude_user_id=user_id if user_role == "donor" else None,
    )
    stats = snapshot["stats"]

    st.markdown(
        f"""
        <div class="rs-kpi-grid" style="grid-template-columns:repeat(5,minmax(0,1fr));margin-top:0;">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Available Donors</div>
            <div class="rs-kpi-value" style="color:#15803D;">{stats['available_live_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Matching ({bg_filter})</div>
            <div class="rs-kpi-value accent">{stats['matching_blood_group_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Active Requests</div>
            <div class="rs-kpi-value">{stats['active_requests_nearby']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Hospitals / Banks</div>
            <div class="rs-kpi-value">{stats['verified_hospitals_nearby'] + stats['verified_blood_banks_nearby']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Last Refreshed</div>
            <div class="rs-kpi-value" style="font-size:1.05rem;">{snapshot['refreshed_at']}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    fmap = render_google_style_map(
        center_lat=center_lat,
        center_lon=center_lon,
        radius_km=radius_km,
        center_label=center_label,
        snapshot=snapshot,
    )
    st_folium(
        fmap,
        height=540,
        use_container_width=True,
        returned_objects=[],
        key=f"gmap_{bg_filter}_{radius_km}_{available_only}_{verified_only}_{show_requests}_{show_hospitals}_{show_blood_banks}_{show_doctors}_{show_labs}_{city_filter}",
    )

    tab_d, tab_r, tab_f, tab_p = st.tabs(
        [
            f"Donors ({len(snapshot['donors'])})",
            f"Requests ({len(snapshot['requests'])})",
            f"Hospitals & Banks ({len(snapshot['hospitals']) + len(snapshot['blood_banks'])})",
            f"Doctors & Labs ({len(snapshot.get('doctors', [])) + len(snapshot.get('labs', []))})",
        ]
    )
    with tab_d:
        if not snapshot["donors"]:
            empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
            if empty_img.exists():
                st.image(str(empty_img), width=120)
            st.info(
                "No consenting donors match your current filters. Adjust radius or blood group, "
                "or verify that donors have enabled discovery and location consent."
            )
        else:
            for d in snapshot["donors"][:30]:
                dist_txt = f"~{d['distance_km']} km" if d["distance_km"] is not None else "City match"
                ver_txt = " · Verified Donor" if d["is_verified_donor"] else ""
                dot_color = "#16A34A" if d["presence"] == "Available" else "#F97316"
                st.markdown(
                    f"""
                    <div class="rs-timeline-item">
                      <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:{dot_color};margin-right:6px;"></span>
                      <strong>{d['display_name']}</strong> · <span style="color:#DC2626;font-weight:700;">{d['blood_group']}</span>
                      · {d['presence']} · {dist_txt} · Updated {d['last_seen_label']}{ver_txt}
                      <div style="font-size:0.8rem;color:#64748B;margin-top:0.2rem;">
                        Area: {d['location_label']}, {d['city']} · Private phone & exact address hidden
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_r:
        if not snapshot["requests"]:
            st.caption("No active blood requests inside this filter.")
        else:
            for r in snapshot["requests"][:25]:
                dist_txt = f"~{r['distance_km']} km" if r["distance_km"] is not None else "City match"
                osm_url = build_osm_directions_url(
                    r["hospital_name"], r["city"], r["latitude"], r["longitude"]
                )
                c1, c2 = st.columns([4, 1.2], vertical_alignment="center")
                c1.markdown(
                    f"**{r['required_blood_group']}** ({r['units_required']} unit(s)) · "
                    f"{r['hospital_name']}, {r['city']} · {r['emergency_priority']} · {dist_txt}"
                )
                c2.link_button("Directions", osm_url, use_container_width=True)

    with tab_f:
        facs = snapshot["hospitals"] + snapshot["blood_banks"]
        if not facs:
            st.caption("No verified hospitals or blood banks inside this radius yet.")
        else:
            for fac in facs:
                dist_txt = f"~{fac['distance_km']} km" if fac["distance_km"] is not None else fac["city"]
                osm_url = build_osm_directions_url(
                    fac["name"], fac["city"], fac["latitude"], fac["longitude"]
                )
                c1, c2 = st.columns([4, 1.2], vertical_alignment="center")
                c1.markdown(
                    f"**{fac['name']}** ({fac['facility_type']} · Verified) — "
                    f"{fac['address_area']}, {fac['city']} · {dist_txt} · Desk: {fac['contact_number']}"
                )
                c2.link_button("Directions", osm_url, use_container_width=True)

    with tab_p:
        providers = snapshot.get("doctors", []) + snapshot.get("labs", [])
        if not providers:
            st.caption("No doctors, clinics, or diagnostic laboratories in this radius yet.")
        else:
            for prov in providers:
                dist_txt = f"~{prov['distance_km']} km" if prov["distance_km"] is not None else prov["city"]
                ver_txt = "Verified" if prov["is_verified"] else "Unverified"
                osm_url = build_osm_directions_url(
                    prov["name"], prov["city"], prov["latitude"], prov["longitude"]
                )
                c1, c2 = st.columns([4, 1.2], vertical_alignment="center")
                c1.markdown(
                    f"**{prov['name']}** ({prov['category']} · {ver_txt}) — "
                    f"{prov['address_area']}, {prov['city']} · {dist_txt} · Phone: {prov['contact_number']}"
                )
                c2.link_button("Directions", osm_url, use_container_width=True)


def render_live_donor_map_page() -> None:
    user = require_auth()
    if not user:
        return
    profile = get_user_profile(user.id)

    h_img, h_txt, h_status = st.columns([0.85, 3.3, 1.35], vertical_alignment="center")
    map_img = IMAGES_DIR / "cartoon_live_map.jpg"
    if map_img.exists():
        h_img.image(str(map_img), width=100)
    with h_txt:
        st.markdown('<h2 class="rs-page-title">Unified Healthcare Map</h2>', unsafe_allow_html=True)
        st.caption(
            "Consenting blood donors, blood requests, hospitals, blood banks, doctors, clinics, "
            "and diagnostic labs on OpenStreetMap-compatible tiles (periodic DB refresh, not continuous GPS)."
        )
    with h_status:
        auto_refresh = st.toggle(
            "Auto-Refresh (20s)", value=True, key="map_auto_refresh_toggle"
        )
        badge_bg = "#DCFCE7" if auto_refresh else "#F1F5F9"
        badge_fg = "#166534" if auto_refresh else "#475569"
        label = "LIVE DB REFRESH" if auto_refresh else "MANUAL MODE"
        st.markdown(
            f'<div style="display:inline-block;background:{badge_bg};color:{badge_fg};'
            f'font-size:0.72rem;font-weight:700;padding:0.25rem 0.65rem;border-radius:999px;">{label}</div>',
            unsafe_allow_html=True,
        )

    st.info(MEDICAL_DISCLAIMER)

    # Google-Maps-style layout: Left Filter Panel + Large Interactive Map beside it
    panel_col, map_col = st.columns([1.05, 2.55], gap="large")

    with panel_col:
        st.markdown("### Map Filters")
        preset_bg = st.session_state.pop("find_to_map_bg", None)
        preset_city = st.session_state.pop("find_to_map_city", None)
        preset_rad = st.session_state.pop("find_to_map_radius", None)

        bg_options = ["All"] + BLOOD_GROUPS
        bg_filter = st.selectbox(
            "Blood Group",
            options=bg_options,
            index=bg_options.index(preset_bg) if preset_bg in bg_options else 0,
            key="lm_bg",
        )
        radius_km = st.selectbox(
            "Distance Radius",
            options=DISTANCE_FILTERS_KM,
            index=DISTANCE_FILTERS_KM.index(preset_rad)
            if preset_rad in DISTANCE_FILTERS_KM
            else 2,
            format_func=lambda k: f"Within {k} km",
            key="lm_radius",
        )
        city_filter = st.text_input(
            "Search City or Area",
            value=preset_city if preset_city is not None else (profile.city if profile else ""),
            placeholder="e.g. Pune, Kothrud",
            key="lm_city",
        )

        st.divider()
        st.markdown("**Layers & Eligibility Filters**")
        available_only = st.checkbox("Available donors only", value=True, key="lm_avail")
        include_recent = st.checkbox("Show recently active (≤24h)", value=True, key="lm_recent")
        verified_only = st.checkbox("Verified donors only", value=False, key="lm_ver")
        show_requests = st.checkbox("Emergency requests", value=True, key="lm_req")
        show_hospitals = st.checkbox("Nearby hospitals", value=True, key="lm_hosp")
        show_blood_banks = st.checkbox("Nearby blood banks", value=True, key="lm_bb")
        show_doctors = st.checkbox("Doctors & clinics", value=True, key="lm_docs")
        show_labs = st.checkbox("Diagnostic laboratories", value=True, key="lm_labs")

        if st.button("Refresh Map Now", type="primary", use_container_width=True):
            st.rerun()

        with st.expander("Update Map Center / Coordinates"):
            geo_q = st.text_input("OpenStreetMap lookup", value=city_filter, key="lm_geo")
            if st.button("Search Area", use_container_width=True):
                lat_f, lon_f, msg = geocode_place(geo_q)
                if lat_f is not None and lon_f is not None:
                    st.session_state["map_override_lat"] = lat_f
                    st.session_state["map_override_lon"] = lon_f
                    st.session_state["map_override_label"] = geo_q
                    st.success(msg)
                else:
                    st.warning(msg)

            m_lat = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=float(st.session_state.get("map_override_lat", profile.latitude if (profile and profile.latitude) else 0.0)),
                format="%.4f",
            )
            m_lon = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=float(st.session_state.get("map_override_lon", profile.longitude if (profile and profile.longitude) else 0.0)),
                format="%.4f",
            )
            if st.button("Apply Center", use_container_width=True):
                if m_lat != 0.0 or m_lon != 0.0:
                    st.session_state["map_override_lat"] = m_lat
                    st.session_state["map_override_lon"] = m_lon
                    st.session_state["map_override_label"] = city_filter or "Selected Area"
                else:
                    st.session_state.pop("map_override_lat", None)
                    st.session_state.pop("map_override_lon", None)
                st.rerun()

        st.caption(LOCATION_PRIVACY_NOTE)

    center_lat = st.session_state.get(
        "map_override_lat",
        profile.latitude if (profile and profile.location_consent and profile.latitude is not None) else None,
    )
    center_lon = st.session_state.get(
        "map_override_lon",
        profile.longitude if (profile and profile.location_consent and profile.longitude is not None) else None,
    )
    center_label = st.session_state.get(
        "map_override_label",
        f"{profile.location_label}, {profile.city}" if profile else (city_filter or "Map Center"),
    )

    with map_col:
        if auto_refresh and hasattr(st, "fragment"):
            @st.fragment(run_every=f"{MAP_AUTO_REFRESH_SECONDS}s")
            def _auto_map_fragment():
                _render_live_map_body(
                    user.id, user.role, center_lat, center_lon, center_label,
                    city_filter, int(radius_km), bg_filter, available_only,
                    verified_only, include_recent, show_requests, show_hospitals, show_blood_banks,
                    show_doctors, show_labs,
                )
            _auto_map_fragment()
        else:
            _render_live_map_body(
                user.id, user.role, center_lat, center_lon, center_label,
                city_filter, int(radius_km), bg_filter, available_only,
                verified_only, include_recent, show_requests, show_hospitals, show_blood_banks,
                show_doctors, show_labs,
            )
