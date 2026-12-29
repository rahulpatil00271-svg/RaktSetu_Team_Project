"""Upgraded Donor Dashboard with cartoon header, prominent availability toggle, and KPI cards."""

import streamlit as st
from streamlit_folium import st_folium

from config import (
    AVAILABILITY_STATUSES,
    DISTANCE_FILTERS_KM,
    IMAGES_DIR,
    MEDICAL_DISCLAIMER,
)
from modules.authentication import require_auth
from modules.donor import (
    get_donor_accepted_responses,
    get_donor_availability,
    list_donation_history,
    respond_to_request,
    update_donor_availability,
)
from modules.location import build_matching_map, build_osm_directions_url
from modules.matching import find_matching_requests_for_donor
from modules.notifications import list_notifications
from modules.profile import get_user_profile
from modules.verification import submit_suspicious_report


def render_donor_dashboard() -> None:
    user = require_auth(allowed_roles={"donor", "admin"})
    if not user:
        return

    profile = get_user_profile(user.id)
    if not profile and user.role == "donor":
        st.info("Please complete your profile first so nearby requests can be discovered.")
        st.session_state["current_page"] = "profile_onboarding"
        st.rerun()
        return

    availability = get_donor_availability(user.id)
    history_records = list_donation_history(user.id)
    accepted_responses = get_donor_accepted_responses(user.id)

    # Welcome banner with donor cartoon illustration and prominent AVAILABLE / UNAVAILABLE toggle
    h_img, h_txt, h_toggle = st.columns([0.9, 2.9, 1.8], vertical_alignment="center")
    donor_img = IMAGES_DIR / "cartoon_donor.jpg"
    if donor_img.exists():
        h_img.image(str(donor_img), width=110)
    with h_txt:
        st.markdown(f'<h2 class="rs-page-title">Welcome, {user.full_name}</h2>', unsafe_allow_html=True)
        st.caption(
            f"Donor workspace · {profile.location_label + ', ' + profile.city if profile else 'Set location in Profile'}"
        )
    with h_toggle:
        is_avail = availability.status == "Available"
        toggled = st.toggle(
            "AVAILABLE" if is_avail else "UNAVAILABLE",
            value=is_avail,
            key="donor_avail_quick_toggle",
        )
        if toggled != is_avail:
            new_stat = "Available" if toggled else "Temporarily Unavailable"
            ok, msg = update_donor_availability(
                user.id, new_stat, availability.max_distance_km, availability.notes or ""
            )
            if ok:
                st.success(msg)
                st.rerun()

    st.warning(MEDICAL_DISCLAIMER)

    radius = st.selectbox(
        "Nearby Request Distance Filter",
        options=DISTANCE_FILTERS_KM,
        index=DISTANCE_FILTERS_KM.index(availability.max_distance_km)
        if availability.max_distance_km in DISTANCE_FILTERS_KM
        else 2,
        format_func=lambda km: f"Within {km} km",
        key="donor_radius_filter",
    )
    matches = find_matching_requests_for_donor(user.id, max_distance_km=int(radius)) if profile else []

    st.markdown(
        f"""
        <div class="rs-kpi-grid">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Blood Group</div>
            <div class="rs-kpi-value accent">{profile.blood_group if profile else '-'}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Current Availability</div>
            <div class="rs-kpi-value" style="font-size:1.2rem;">{availability.status}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Nearby Matching Requests</div>
            <div class="rs-kpi-value">{len(matches)}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Total Donation Records</div>
            <div class="rs-kpi-value">{len(history_records)}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_requests, tab_avail, tab_activity = st.tabs(
        [f"Nearby Requests ({len(matches)})", "Availability Settings", "Recent Activity"]
    )

    with tab_requests:
        if matches:
            fmap = build_matching_map(
                center_lat=profile.latitude if (profile and profile.location_consent) else None,
                center_lon=profile.longitude if (profile and profile.location_consent) else None,
                radius_km=int(radius),
                hospital_label=f"Your Area ({profile.city})" if profile else "Search Center",
                donors=[],
                requests_list=matches,
            )
            st_folium(
                fmap,
                height=310,
                use_container_width=True,
                returned_objects=[],
                key=f"donor_map_{radius}",
            )
            st.caption("Showing approximate straight-line distances only. No invented ETAs.")

            for req in matches:
                dist_txt = (
                    f"~{req['distance_km']} km away"
                    if req["distance_km"] is not None
                    else "Same city (approx. coordinates unavailable)"
                )
                hosp_note = "Verified Hospital" if req["hospital_verified"] else "Hospital Verification Pending"
                admin_note = " · Admin Verified" if req.get("is_verified_by_admin") else ""
                flag_note = " · Flagged for Review" if req["is_flagged"] else ""
                with st.container(border=True):
                    top_l, top_r = st.columns([3, 1])
                    with top_l:
                        st.markdown(
                            f"### {req['required_blood_group']} · {req['units_required']} unit(s) · "
                            f"{req['emergency_priority']} Priority"
                        )
                        st.markdown(
                            f"**{req['hospital_name']}** ({hosp_note}{admin_note}) — "
                            f"{req['hospital_location']}, {req['city']} · {dist_txt}{flag_note}"
                        )
                        st.caption(
                            f"Required Date: {req['required_date']} · Request Status: {req['status']}"
                        )
                        if req["additional_info"]:
                            st.write(req["additional_info"])
                    with top_r:
                        osm_url = build_osm_directions_url(
                            req["hospital_name"], req["city"], req["latitude"], req["longitude"]
                        )
                        st.link_button("Map Directions", osm_url, use_container_width=True)

                    if req["my_response"]:
                        st.info(f"Your response: {req['my_response']}")
                    else:
                        consent = st.checkbox(
                            "Consent to share my mobile/email with this patient upon accepting",
                            value=bool(profile.consent_contact_sharing) if profile else False,
                            key=f"consent_{req['request_id']}",
                        )
                        msg_note = st.text_input(
                            "Optional message to patient",
                            placeholder="e.g. Available this evening after 6 PM",
                            key=f"dmsg_{req['request_id']}",
                        )
                        b1, b2, b3 = st.columns([1, 1, 1])
                        if b1.button("Accept Request", type="primary", key=f"acc_{req['request_id']}", use_container_width=True):
                            ok, msg = respond_to_request(
                                req["request_id"], user.id, "Accepted", consent, msg_note
                            )
                            st.success(msg) if ok else st.error(msg)
                            st.rerun()
                        if b2.button("Decline", key=f"dec_{req['request_id']}", use_container_width=True):
                            ok, msg = respond_to_request(
                                req["request_id"], user.id, "Declined", False, msg_note
                            )
                            st.info(msg) if ok else st.error(msg)
                            st.rerun()
                        with b3.popover("Report Suspicious", use_container_width=True):
                            rep_reason = st.selectbox(
                                "Reason",
                                [
                                    "Suspicious or fake emergency",
                                    "Invalid hospital details",
                                    "Harassment or spam",
                                    "Other safety concern",
                                ],
                                key=f"drep_r_{req['request_id']}",
                            )
                            rep_det = st.text_area("Details", key=f"drep_d_{req['request_id']}")
                            if st.button("Send Report", key=f"drep_btn_{req['request_id']}"):
                                ok, msg = submit_suspicious_report(
                                    req["request_id"], user.id, rep_reason, rep_det
                                )
                                st.success(msg) if ok else st.error(msg)
        else:
            st.info(
                "No nearby matching active blood requests right now within your selected radius."
            )

    with tab_avail:
        st.subheader("Update Availability Preferences")
        with st.form("availability_form"):
            new_status = st.radio(
                "Current Availability",
                options=AVAILABILITY_STATUSES,
                index=AVAILABILITY_STATUSES.index(availability.status)
                if availability.status in AVAILABILITY_STATUSES
                else 0,
                horizontal=True,
            )
            max_km = st.selectbox(
                "Preferred Maximum Notification Distance",
                options=DISTANCE_FILTERS_KM,
                index=DISTANCE_FILTERS_KM.index(availability.max_distance_km)
                if availability.max_distance_km in DISTANCE_FILTERS_KM
                else 2,
                format_func=lambda km: f"{km} km",
            )
            notes = st.text_input(
                "Optional Note",
                value=availability.notes or "",
                placeholder="e.g. Prefer weekday evenings",
            )
            save_avail = st.form_submit_button("Save Availability", type="primary")
        if save_avail:
            ok, msg = update_donor_availability(user.id, new_status, int(max_km), notes)
            st.success(msg) if ok else st.error(msg)
            st.rerun()

    with tab_activity:
        st.subheader("Recent Activity")
        if accepted_responses:
            st.markdown("**Requests You Accepted**")
            for resp in accepted_responses[:5]:
                req_obj = resp.blood_request
                if req_obj:
                    st.markdown(
                        f"- **{req_obj.required_blood_group}** at {req_obj.hospital_name}, {req_obj.city} · "
                        f"Status: {req_obj.status}"
                    )
        notifs = list_notifications(user.id)[:5]
        if notifs:
            st.markdown("**Latest Notifications**")
            for n in notifs:
                st.markdown(
                    f"""
                    <div class="rs-timeline-item">
                      <strong>{n.title}</strong>
                      <div style="font-size:0.82rem;color:#64748B;">{n.created_at.strftime('%Y-%m-%d %H:%M UTC')}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        if not accepted_responses and not notifs:
            st.caption("No donor activity yet.")
        if st.button("Open Full History Timeline"):
            st.session_state["current_page"] = "history"
            st.rerun()
