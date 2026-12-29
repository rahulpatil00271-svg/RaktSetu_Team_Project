"""Upgraded Patient Dashboard with cartoon welcome card, KPIs, and request views."""

from datetime import date

import streamlit as st
from streamlit_folium import st_folium

from config import (
    BLOOD_GROUPS,
    DISTANCE_FILTERS_KM,
    IMAGES_DIR,
    LOCATION_PRIVACY_NOTE,
    MEDICAL_DISCLAIMER,
    PRIORITY_LEVELS,
)
from modules.authentication import require_auth
from modules.location import build_matching_map, build_osm_directions_url, geocode_place
from modules.matching import find_matching_donors, query_live_map_data
from modules.notifications import list_notifications
from modules.patient import (
    build_response_rows,
    cancel_blood_request,
    create_blood_request,
    get_patient_requests,
    mark_request_completed,
)
from modules.profile import get_user_profile
from modules.verification import submit_suspicious_report


def _render_create_request_form(user, profile) -> None:
    if st.session_state.get("last_req_success"):
        info = st.session_state.pop("last_req_success")
        s_img, s_txt = st.columns([1.1, 3.2], vertical_alignment="center")
        succ_path = IMAGES_DIR / "cartoon_success.jpg"
        if succ_path.exists():
            s_img.image(str(succ_path), width=150)
        with s_txt:
            st.success(info["msg"])
            c1, c2 = st.columns(2)
            if c1.button("View on Live Donor Map", type="primary", use_container_width=True):
                st.session_state["find_to_map_bg"] = info["bg"]
                st.session_state["find_to_map_city"] = info["city"]
                st.session_state["current_page"] = "live_map"
                st.rerun()
            if c2.button("View My Requests", use_container_width=True):
                st.session_state["current_page"] = "my_requests"
                st.rerun()

    hdr_l, hdr_r = st.columns([0.9, 4.1], vertical_alignment="center")
    req_img = IMAGES_DIR / "cartoon_request_hospital.jpg"
    if req_img.exists():
        hdr_l.image(str(req_img), width=110)
    with hdr_r:
        st.subheader("Create Blood Request")
        st.caption(
            "Submit urgent blood details to notify consenting nearby potential donors immediately inside the app."
        )

    with st.expander("Optional: Look up hospital coordinates via OpenStreetMap"):
        c1, c2 = st.columns([3, 1])
        q = c1.text_input(
            "Hospital or area name",
            placeholder="e.g. Sahyadri Hospital, Pune",
            key="patient_geo_query",
        )
        if c2.button("Lookup", use_container_width=True, key="patient_geo_btn"):
            lat_f, lon_f, info = geocode_place(q)
            if lat_f is not None and lon_f is not None:
                st.session_state["req_lat"] = lat_f
                st.session_state["req_lon"] = lon_f
                st.success(f"{info} ({lat_f}, {lon_f})")
            else:
                st.warning(info)

    default_lat = st.session_state.get(
        "req_lat", profile.latitude if profile and profile.latitude is not None else 0.0
    )
    default_lon = st.session_state.get(
        "req_lon", profile.longitude if profile and profile.longitude is not None else 0.0
    )

    with st.form("create_blood_request_form"):
        r1, r2, r3 = st.columns(3)
        bg = r1.selectbox(
            "Required Blood Group *",
            options=BLOOD_GROUPS,
            index=BLOOD_GROUPS.index(profile.blood_group)
            if profile and profile.blood_group in BLOOD_GROUPS
            else 0,
        )
        units = r2.number_input("Units Required *", min_value=1, max_value=20, value=1, step=1)
        priority = r3.selectbox("Emergency Priority *", options=PRIORITY_LEVELS, index=1)

        c_name, c_date = st.columns(2)
        patient_name = c_name.text_input("Patient Name *", value=user.full_name)
        required_date = c_date.date_input("Required Date *", min_value=date.today(), value=date.today())

        h1, h2 = st.columns(2)
        hospital_name = h1.text_input("Hospital / Blood Bank Name *", placeholder="e.g. City General Hospital")
        city = h2.text_input("City *", value=profile.city if profile else "", placeholder="e.g. Pune")
        hospital_location = st.text_input(
            "Hospital Area / Location *",
            value=profile.location_label if profile else "",
            placeholder="e.g. Deccan Gymkhana",
        )

        rad_col, lat_col, lon_col = st.columns(3)
        search_radius = rad_col.selectbox(
            "Search Radius (km)", options=DISTANCE_FILTERS_KM, index=2
        )
        lat_in = lat_col.number_input(
            "Hospital Latitude (optional)", min_value=-90.0, max_value=90.0, value=float(default_lat), format="%.4f"
        )
        lon_in = lon_col.number_input(
            "Hospital Longitude (optional)", min_value=-180.0, max_value=180.0, value=float(default_lon), format="%.4f"
        )

        additional_info = st.text_area(
            "Additional Information (optional)",
            placeholder="Component note (e.g. whole blood / platelets) or hospital blood bank desk hours.",
            max_chars=500,
        )
        contact_consent = st.checkbox(
            "Share my contact info with donors who accept this request and grant mutual consent",
            value=True,
        )
        st.caption(LOCATION_PRIVACY_NOTE)

        submitted = st.form_submit_button("Submit Blood Request", type="primary", use_container_width=True)

    if submitted:
        lat_val = lat_in if (lat_in != 0.0 or lon_in != 0.0) else None
        lon_val = lon_in if (lat_in != 0.0 or lon_in != 0.0) else None
        with st.spinner("Saving request and running preliminary donor matching..."):
            ok, msg, created, _ = create_blood_request(
                patient_user_id=user.id,
                required_blood_group=bg,
                units_required=int(units),
                patient_name=patient_name,
                hospital_name=hospital_name,
                hospital_location=hospital_location,
                city=city,
                latitude=lat_val,
                longitude=lon_val,
                emergency_priority=priority,
                required_date=required_date,
                additional_info=additional_info,
                search_radius_km=int(search_radius),
                contact_sharing_consent=contact_consent,
            )
        if ok and created:
            st.session_state.pop("req_lat", None)
            st.session_state.pop("req_lon", None)
            st.session_state["last_req_success"] = {"msg": msg, "bg": bg, "city": city}
            st.rerun()
        else:
            st.error(msg)


def _render_requests_list(user, requests_list) -> None:
    if not requests_list:
        empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
        if empty_img.exists():
            st.image(str(empty_img), width=150)
        st.info("No blood requests created yet.")
        if st.button("Create Your First Blood Request", type="primary"):
            st.session_state["current_page"] = "create_request"
            st.rerun()
        return

    radius_filter = st.selectbox(
        "Preliminary Match Distance Filter",
        options=DISTANCE_FILTERS_KM,
        index=2,
        format_func=lambda km: f"Within {km} km",
        key="patient_match_radius",
    )

    for req in requests_list:
        hosp_lbl = (
            "Verified Hospital"
            if (req.hospital and req.hospital.is_verified)
            else "Hospital Verification Pending"
        )
        admin_ver = " · Admin Verified" if req.is_verified_by_admin else ""
        with st.expander(
            f"#{req.id} · {req.required_blood_group} ({req.units_required} unit(s)) · "
            f"{req.hospital_name}, {req.city} · {req.status} · {req.emergency_priority}{admin_ver}",
            expanded=(req.status in {"Pending", "Donor Found", "Accepted"}),
        ):
            meta_col, action_col = st.columns([3, 1])
            with meta_col:
                st.markdown(
                    f"**Patient:** {req.patient_name} · "
                    f"**Required Date:** {req.required_date.isoformat()} · "
                    f"**Hospital:** {hosp_lbl}"
                )
                st.write(f"Location: {req.hospital_location}, {req.city}")
                if req.additional_info:
                    st.caption(f"Notes: {req.additional_info}")
                osm_url = build_osm_directions_url(
                    req.hospital_name, req.city, req.latitude, req.longitude
                )
                st.link_button("Open in OpenStreetMap", osm_url)

            with action_col:
                if req.status not in {"Completed", "Cancelled"}:
                    if st.button("Mark Completed", key=f"complete_{req.id}", use_container_width=True):
                        ok, msg = mark_request_completed(req.id, user.id)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()
                    if st.button("Cancel Request", key=f"cancel_{req.id}", use_container_width=True):
                        ok, msg = cancel_blood_request(req.id, user.id)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()

            matches = find_matching_donors(
                req, max_distance_km=int(radius_filter), only_available=True
            )
            st.markdown(f"**Preliminary Nearby Potential Donors: {len(matches)}**")
            if matches:
                fmap = build_matching_map(
                    center_lat=req.latitude,
                    center_lon=req.longitude,
                    radius_km=int(radius_filter),
                    hospital_label=req.hospital_name,
                    donors=matches,
                )
                st_folium(
                    fmap,
                    height=290,
                    use_container_width=True,
                    returned_objects=[],
                    key=f"pat_map_{req.id}_{radius_filter}",
                )
                for d in matches:
                    dist_str = (
                        f"~{d['distance_km']} km"
                        if d["distance_km"] is not None
                        else "Same city (no coordinates)"
                    )
                    st.markdown(
                        f"- **{d['blood_group']}** · {d['location_label']}, {d['city']} · "
                        f"{dist_str} · Self-reported donations: {d['self_reported_donations']} · "
                        f"Contact: {d['contact_preview']}"
                    )
            else:
                st.caption("No consenting available preliminary matches found within this radius yet.")

            responses = build_response_rows(req)
            st.markdown(f"**Donor Responses ({len(responses)})**")
            if responses:
                for row in responses:
                    contact_line = (
                        f"Mobile: {row['mobile']} · Email: {row['email']}"
                        if row["contact_shared"]
                        else "Contact details hidden until mutual consent is granted."
                    )
                    st.markdown(
                        f"- **{row['donor_name']}** ({row['blood_group']}) — "
                        f"**{row['response_status']}** · {row['responded_at']} · {contact_line}"
                    )
            else:
                st.caption("No donor responses recorded yet.")

            with st.popover("Report Issue"):
                reason = st.selectbox(
                    "Reason",
                    [
                        "Suspicious or duplicate request",
                        "Incorrect hospital information",
                        "Unverified contact details",
                        "Other safety concern",
                    ],
                    key=f"rep_reason_{req.id}",
                )
                details = st.text_area("Details (optional)", key=f"rep_det_{req.id}")
                if st.button("Submit Report", key=f"rep_sub_{req.id}"):
                    ok, msg = submit_suspicious_report(req.id, user.id, reason, details)
                    st.success(msg) if ok else st.error(msg)


def render_patient_dashboard(mode: str = "overview") -> None:
    user = require_auth(allowed_roles={"patient", "admin"})
    if not user:
        return

    profile = get_user_profile(user.id)
    if not profile and user.role == "patient":
        st.info("Please complete your profile first before submitting blood requests.")
        st.session_state["current_page"] = "profile_onboarding"
        st.rerun()
        return

    # Welcome header with patient cartoon illustration
    w_img, w_txt, w_cta = st.columns([0.9, 3.2, 1.3], vertical_alignment="center")
    pat_img = IMAGES_DIR / "cartoon_patient.jpg"
    if pat_img.exists():
        w_img.image(str(pat_img), width=110)
    with w_txt:
        title_map = {
            "overview": f"Welcome, {user.full_name}",
            "create": "Create Blood Request",
            "requests": "My Blood Requests",
        }
        st.markdown(
            f'<h2 class="rs-page-title">{title_map.get(mode, "Patient Dashboard")}</h2>',
            unsafe_allow_html=True,
        )
        st.caption(
            f"Patient workspace · Blood Group: {profile.blood_group if profile else 'Not set'} · "
            f"{profile.city if profile else 'Set location in Profile'}"
        )
    with w_cta:
        if mode != "create":
            if st.button("+ Create Request", type="primary", use_container_width=True, key="pat_top_cta"):
                st.session_state["current_page"] = "create_request"
                st.rerun()

    st.warning(MEDICAL_DISCLAIMER)

    if mode == "create":
        _render_create_request_form(user, profile)
        return

    requests_list = get_patient_requests(user.id)

    if mode == "requests":
        _render_requests_list(user, requests_list)
        return

    # Overview mode KPI cards computed strictly from database
    active_count = sum(1 for r in requests_list if r.status in {"Pending", "Donor Found", "Accepted"})
    accepted_count = sum(1 for r in requests_list if r.status == "Accepted")
    completed_count = sum(1 for r in requests_list if r.status == "Completed")
    nearby_data = query_live_map_data(
        center_lat=profile.latitude if (profile and profile.location_consent) else None,
        center_lon=profile.longitude if (profile and profile.location_consent) else None,
        city_filter=profile.city if profile else "",
        radius_km=25,
        blood_group_filter=profile.blood_group if profile else "All",
        exclude_user_id=user.id,
    )

    st.markdown(
        f"""
        <div class="rs-kpi-grid">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Active Blood Requests</div>
            <div class="rs-kpi-value accent">{active_count}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Potential Donors Nearby</div>
            <div class="rs-kpi-value">{nearby_data['stats']['matching_blood_group_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Accepted Requests</div>
            <div class="rs-kpi-value">{accepted_count}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Completed Requests</div>
            <div class="rs-kpi-value">{completed_count}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.6, 1.0], gap="large")
    with left_col:
        st.subheader("Recent Blood Requests")
        if not requests_list:
            st.info("No requests yet. Click '+ Create Request' to find nearby potential donors.")
        else:
            for req in requests_list[:5]:
                st.markdown(
                    f"""
                    <div class="rs-card">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                        <div>
                          <strong style="color:#DC2626;font-size:1.1rem;">{req.required_blood_group}</strong>
                          <span style="font-weight:700;"> · {req.hospital_name}</span>
                        </div>
                        <span style="font-size:0.82rem;color:#64748B;">{req.status} · {req.emergency_priority}</span>
                      </div>
                      <div style="font-size:0.88rem;color:#475569;margin-top:0.35rem;">
                        {req.units_required} unit(s) · {req.hospital_location}, {req.city} · Needed: {req.required_date.isoformat()}
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            if st.button("Manage All Requests", use_container_width=True):
                st.session_state["current_page"] = "my_requests"
                st.rerun()

    with right_col:
        st.subheader("Recent Activity")
        notifs = list_notifications(user.id)[:5]
        if not notifs:
            st.caption("No recent updates yet.")
        else:
            for n in notifs:
                st.markdown(
                    f"""
                    <div class="rs-timeline-item">
                      <strong>{n.title}</strong>
                      <div style="font-size:0.82rem;color:#64748B;margin-top:0.15rem;">
                        {n.created_at.strftime('%Y-%m-%d %H:%M UTC')}
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        if st.button("Open Live Donor Map", use_container_width=True):
            st.session_state["current_page"] = "live_map"
            st.rerun()
