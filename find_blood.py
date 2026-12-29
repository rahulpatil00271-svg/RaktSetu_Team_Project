"""Upgraded Find Blood search page with donor cards, verification badges, and View on Map."""

from datetime import date

import streamlit as st

from config import (
    BLOOD_GROUPS,
    DISTANCE_FILTERS_KM,
    FACILITY_TYPES,
    IMAGES_DIR,
    MEDICAL_DISCLAIMER,
)
from modules.authentication import require_auth
from modules.map_service import query_map_snapshot
from modules.profile import get_user_profile
from modules.verification import add_hospital


def render_find_blood_page() -> None:
    user = require_auth()
    if not user:
        return
    profile = get_user_profile(user.id)

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    pat_img = IMAGES_DIR / "cartoon_patient.jpg"
    if pat_img.exists():
        c_img.image(str(pat_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">Find Blood</h2>', unsafe_allow_html=True)
        st.caption(
            "Search consenting potential donors and verified facilities from the live database."
        )

    st.warning(MEDICAL_DISCLAIMER)

    f1, f2, f3, f4 = st.columns([1.1, 1.8, 1.1, 1.2])
    bg = f1.selectbox(
        "Blood Group",
        options=BLOOD_GROUPS,
        index=BLOOD_GROUPS.index(profile.blood_group)
        if profile and profile.blood_group in BLOOD_GROUPS
        else 0,
    )
    city = f2.text_input("City or Area", value=profile.city if profile else "", placeholder="e.g. Pune")
    radius = f3.selectbox(
        "Distance Radius", options=DISTANCE_FILTERS_KM, index=2, format_func=lambda k: f"{k} km"
    )
    available_only = f4.checkbox("Available only", value=True)

    center_lat = profile.latitude if (profile and profile.location_consent) else None
    center_lon = profile.longitude if (profile and profile.location_consent) else None

    snapshot = query_map_snapshot(
        center_lat=center_lat,
        center_lon=center_lon,
        city_filter=city,
        radius_km=int(radius),
        blood_group=bg,
        available_only=available_only,
        exclude_user_id=user.id,
    )
    matched = [d for d in snapshot["donors"] if d["matches_filter"]]

    st.markdown(
        f"""
        <div class="rs-kpi-grid">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Potential {bg} Donors</div>
            <div class="rs-kpi-value accent">{len(matched)}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Live Available Nearby</div>
            <div class="rs-kpi-value" style="color:#15803D;">{snapshot['stats']['available_live_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Verified Hospitals / Banks</div>
            <div class="rs-kpi-value">{snapshot['stats']['verified_hospitals_nearby'] + snapshot['stats']['verified_blood_banks_nearby']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Search Radius</div>
            <div class="rs-kpi-value">{radius} km</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    btn_l, btn_r = st.columns([1.4, 1.4])
    if btn_l.button("View Results on Live Donor Map", type="primary", use_container_width=True):
        st.session_state["find_to_map_bg"] = bg
        st.session_state["find_to_map_city"] = city
        st.session_state["find_to_map_radius"] = int(radius)
        st.session_state["current_page"] = "live_map"
        st.rerun()
    if user.role in {"patient", "admin"}:
        if btn_r.button("Create Blood Request", use_container_width=True):
            st.session_state["current_page"] = "create_request"
            st.rerun()

    st.subheader(f"Matching Potential Donors ({len(matched)})")
    if not matched:
        empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
        if empty_img.exists():
            st.image(str(empty_img), width=140)
        st.info("No consenting donors matched these filters. Try increasing the radius or creating a blood request.")
    else:
        for d in matched:
            dist_txt = f"~{d['distance_km']} km" if d["distance_km"] is not None else "Same city"
            ver_txt = "Verified Donor" if d["is_verified_donor"] else "Unverified"
            st.markdown(
                f"""
                <div class="rs-card" style="padding:1rem 1.25rem;">
                  <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
                    <div>
                      <strong style="font-size:1.05rem;">{d['display_name']}</strong>
                      · <strong style="color:#DC2626;">{d['blood_group']}</strong>
                    </div>
                    <span style="font-size:0.8rem;color:#475569;">{d['presence']} · {ver_txt}</span>
                  </div>
                  <div style="font-size:0.85rem;color:#64748B;margin-top:0.25rem;">
                    Area: {d['location_label']}, {d['city']} · Approx. {dist_txt} · Last updated: {d['last_seen_label']}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()
    with st.expander("Register a Hospital or Blood Bank for Admin Verification"):
        with st.form("submit_facility_form"):
            h1, h2 = st.columns(2)
            hn = h1.text_input("Facility Name *")
            htype = h2.selectbox("Facility Type", options=FACILITY_TYPES)
            h3, h4 = st.columns(2)
            hc = h3.text_input("City *", value=city)
            hph = h4.text_input("Official Desk Contact")
            ha = st.text_input("Address / Area *")
            hnote = st.text_area("Verification Note (optional)", max_chars=400)
            if st.form_submit_button("Submit for Verification", type="primary"):
                ok, msg = add_hospital(
                    hn, hc, ha, hph, submitted_by_user_id=user.id,
                    registration_notes=hnote, facility_type=htype,
                )
                st.success(msg) if ok else st.error(msg)
                st.caption(f"Submitted on {date.today().isoformat()}")
