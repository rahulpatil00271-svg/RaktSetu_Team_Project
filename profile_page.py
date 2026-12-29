"""Upgraded Profile page with cartoon illustration and Age -> Gender -> Blood Group -> Location order."""

import streamlit as st

from config import BLOOD_GROUPS, GENDERS, IMAGES_DIR, LOCATION_PRIVACY_NOTE, MEDICAL_DISCLAIMER
from modules.authentication import require_auth
from modules.donor import get_donor_availability
from modules.location import geocode_place
from modules.profile import get_user_profile, upsert_user_profile


def render_profile_page(onboarding: bool = False) -> None:
    user = require_auth()
    if not user:
        return

    existing = get_user_profile(user.id)
    avail = get_donor_availability(user.id) if user.role == "donor" else None

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    img_path = IMAGES_DIR / "cartoon_profile.jpg"
    if img_path.exists():
        c_img.image(str(img_path), width=110)
    with c_txt:
        st.markdown(
            '<h2 class="rs-page-title">Complete Your Profile</h2>'
            if onboarding or not existing
            else '<h2 class="rs-page-title">My Profile</h2>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Priority fields appear first: Age, Gender, Blood Group, and consent-based Location."
        )

    st.info(MEDICAL_DISCLAIMER)

    if existing:
        avail_text = avail.status if avail else user.role.title()
        st.markdown(
            f"""
            <div class="rs-kpi-grid">
              <div class="rs-kpi-card">
                <div class="rs-kpi-label">Age</div>
                <div class="rs-kpi-value">{existing.age} yrs</div>
              </div>
              <div class="rs-kpi-card">
                <div class="rs-kpi-label">Gender</div>
                <div class="rs-kpi-value" style="font-size:1.2rem;">{existing.gender}</div>
              </div>
              <div class="rs-kpi-card">
                <div class="rs-kpi-label">Blood Group</div>
                <div class="rs-kpi-value accent">{existing.blood_group}</div>
              </div>
              <div class="rs-kpi-card">
                <div class="rs-kpi-label">{'Availability' if avail else 'Role'}</div>
                <div class="rs-kpi-value" style="font-size:1.15rem;">{avail_text}</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Optional: Look up approximate coordinates using OpenStreetMap"):
        lookup_col, btn_col = st.columns([3, 1])
        lookup_query = lookup_col.text_input(
            "Search area and city",
            value=f"{existing.location_label}, {existing.city}" if existing else "",
            placeholder="e.g. Shivajinagar, Pune",
            key="profile_geo_query",
        )
        if btn_col.button("Find Area", use_container_width=True):
            found_lat, found_lon, info_msg = geocode_place(lookup_query)
            if found_lat is not None and found_lon is not None:
                st.session_state["profile_found_lat"] = found_lat
                st.session_state["profile_found_lon"] = found_lon
                st.success(f"{info_msg} ({found_lat}, {found_lon})")
            else:
                st.warning(info_msg)

    default_lat = st.session_state.get(
        "profile_found_lat", existing.latitude if existing and existing.latitude is not None else 0.0
    )
    default_lon = st.session_state.get(
        "profile_found_lon", existing.longitude if existing and existing.longitude is not None else 0.0
    )

    with st.form("profile_completion_form"):
        st.subheader("1. Essential Profile Details")
        col_age, col_gender = st.columns(2)
        age = col_age.number_input(
            "1. Age *",
            min_value=1,
            max_value=120,
            value=int(existing.age) if existing else 25,
            step=1,
            help="Age is displayed prominently for profile context only. Medical eligibility is always assessed by blood bank professionals.",
        )
        gender_idx = GENDERS.index(existing.gender) if existing and existing.gender in GENDERS else 0
        gender = col_gender.selectbox("2. Gender *", options=GENDERS, index=gender_idx)

        bg_idx = (
            BLOOD_GROUPS.index(existing.blood_group)
            if existing and existing.blood_group in BLOOD_GROUPS
            else 0
        )
        blood_group = st.selectbox("3. Blood Group *", options=BLOOD_GROUPS, index=bg_idx)

        st.markdown("**4. Location (Consent-Based)**")
        loc_col1, loc_col2 = st.columns(2)
        location_label = loc_col1.text_input(
            "Area / Neighborhood *",
            value=existing.location_label if existing else "",
            placeholder="e.g. Kothrud, Sector 14, Andheri West",
        )
        city = loc_col2.text_input(
            "City *",
            value=existing.city if existing else "",
            placeholder="e.g. Pune",
        )

        location_consent = st.checkbox(
            "I consent to saving approximate latitude/longitude for distance matching. "
            "Do not track my location continuously.",
            value=existing.location_consent if existing else False,
        )
        st.caption(LOCATION_PRIVACY_NOTE)

        coord_col1, coord_col2 = st.columns(2)
        lat_input = coord_col1.number_input(
            "Approximate Latitude (optional)",
            min_value=-90.0,
            max_value=90.0,
            value=float(default_lat),
            format="%.4f",
        )
        lon_input = coord_col2.number_input(
            "Approximate Longitude (optional)",
            min_value=-180.0,
            max_value=180.0,
            value=float(default_lon),
            format="%.4f",
        )

        st.divider()
        st.subheader("2. Account Details")
        acc_col1, acc_col2 = st.columns(2)
        full_name = acc_col1.text_input("Full Name *", value=user.full_name)
        mobile_number = acc_col2.text_input("Mobile Number *", value=user.mobile_number)
        st.text_input("Email Address (read-only)", value=user.email, disabled=True)

        st.divider()
        st.subheader("3. Privacy & Notification Preferences")
        donor_discovery = st.checkbox(
            "Enable donor discovery (appear as a potential match on Live Donor Map)",
            value=existing.donor_discovery_enabled if existing else True,
        )
        notify_in_app = st.checkbox(
            "Receive in-app notifications for preliminary matching blood requests",
            value=existing.notify_in_app if existing else True,
        )
        consent_contact_sharing = st.checkbox(
            "Allow sharing my contact details only after I explicitly accept a request",
            value=existing.consent_contact_sharing if existing else True,
        )
        fut1, fut2, fut3 = st.columns(3)
        notify_email_future = fut1.checkbox(
            "Future Email alerts",
            value=existing.notify_email_future if existing else False,
        )
        notify_sms_future = fut2.checkbox(
            "Future SMS alerts",
            value=existing.notify_sms_future if existing else False,
        )
        notify_browser_future = fut3.checkbox(
            "Future Browser push",
            value=existing.notify_browser_future if existing else False,
        )

        submitted = st.form_submit_button("Save Profile", type="primary", use_container_width=True)

    if submitted:
        lat_val = lat_input if (location_consent and (lat_input != 0.0 or lon_input != 0.0)) else None
        lon_val = lon_input if (location_consent and (lat_input != 0.0 or lon_input != 0.0)) else None
        ok, msg = upsert_user_profile(
            user_id=user.id,
            age=int(age),
            gender=gender,
            blood_group=blood_group,
            location_label=location_label,
            city=city,
            latitude=lat_val,
            longitude=lon_val,
            location_consent=location_consent,
            full_name=full_name,
            mobile_number=mobile_number,
            donor_discovery_enabled=donor_discovery,
            notify_in_app=notify_in_app,
            notify_email_future=notify_email_future,
            notify_sms_future=notify_sms_future,
            notify_browser_future=notify_browser_future,
            consent_contact_sharing=consent_contact_sharing,
        )
        if ok:
            st.session_state["auth_user_name"] = full_name.strip()
            st.session_state.pop("profile_found_lat", None)
            st.session_state.pop("profile_found_lon", None)
            st.success(msg)
            if onboarding:
                if user.role == "patient":
                    st.session_state["current_page"] = "patient_dashboard"
                elif user.role == "admin":
                    st.session_state["current_page"] = "admin_dashboard"
                else:
                    st.session_state["current_page"] = "donor_dashboard"
                st.rerun()
        else:
            st.error(msg)
