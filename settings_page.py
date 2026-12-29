"""Dedicated Privacy, Discovery, Location & Notification Settings page."""

import streamlit as st

from config import DATABASE_URL, IS_POSTGRES, LOCATION_PRIVACY_NOTE, NOTIFICATION_DISCLAIMER
from modules.authentication import require_auth
from modules.profile import get_user_profile, update_privacy_settings


def render_settings_page() -> None:
    user = require_auth()
    if not user:
        return

    st.markdown('<h2 class="rs-page-title">Settings & Privacy Controls</h2>', unsafe_allow_html=True)
    st.caption(
        "You control whether your profile appears in donor discovery, whether approximate location "
        "is saved, and when contact details are shared."
    )

    profile = get_user_profile(user.id)
    if not profile:
        st.info("Please complete your profile first to manage discovery and privacy settings.")
        if st.button("Complete My Profile", type="primary"):
            st.session_state["current_page"] = "profile_onboarding"
            st.rerun()
        return

    with st.form("privacy_settings_form"):
        st.subheader("Discovery & Location Privacy")
        donor_discovery = st.checkbox(
            "Enable donor discovery (appear as a potential match on the Live Donor Map & matching engine)",
            value=bool(profile.donor_discovery_enabled),
        )
        location_consent = st.checkbox(
            "Enable approximate location sharing (turning this off clears saved latitude/longitude immediately)",
            value=bool(profile.location_consent),
        )
        consent_contact = st.checkbox(
            "Allow sharing my mobile number and email only after I explicitly accept a request",
            value=bool(profile.consent_contact_sharing),
        )
        st.caption(LOCATION_PRIVACY_NOTE)

        st.divider()
        st.subheader("Notification Preferences")
        notify_in_app = st.checkbox(
            "In-app notifications (active in RAKTASETU)",
            value=bool(profile.notify_in_app),
        )
        st.caption(NOTIFICATION_DISCLAIMER)
        st.caption("Optional future alert channels (not active until external gateways are configured):")
        c1, c2, c3 = st.columns(3)
        notify_email = c1.checkbox("Email alerts (future)", value=bool(profile.notify_email_future))
        notify_sms = c2.checkbox("SMS alerts (future)", value=bool(profile.notify_sms_future))
        notify_browser = c3.checkbox("Browser push (future)", value=bool(profile.notify_browser_future))

        save_btn = st.form_submit_button("Save Settings", type="primary", use_container_width=True)

    if save_btn:
        ok, msg = update_privacy_settings(
            user_id=user.id,
            donor_discovery_enabled=donor_discovery,
            location_consent=location_consent,
            consent_contact_sharing=consent_contact,
            notify_in_app=notify_in_app,
            notify_email_future=notify_email,
            notify_sms_future=notify_sms,
            notify_browser_future=notify_browser,
        )
        st.success(msg) if ok else st.error(msg)

    st.divider()
    st.subheader("Account & Storage Summary")
    db_mode = "PostgreSQL (DATABASE_URL)" if IS_POSTGRES else "Local Persistent SQLite (data/raktasetu.db)"
    _ = DATABASE_URL  # Never print raw credentials or connection string
    st.markdown(
        f"""
        <div class="rs-card">
          <div><strong>Account:</strong> {user.full_name} ({user.role.title()})</div>
          <div style="margin-top:0.35rem;"><strong>Email:</strong> {user.email}</div>
          <div style="margin-top:0.35rem;"><strong>Database Mode:</strong> {db_mode}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
