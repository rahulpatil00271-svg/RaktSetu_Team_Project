"""Dedicated History page with timeline view, search, and date filters."""

from datetime import date, timedelta

import streamlit as st

from config import DONATION_RECORD_STATUSES, IMAGES_DIR, REQUEST_STATUSES
from modules.authentication import require_auth
from modules.donor import add_donation_history, delete_donation_record
from modules.history import (
    filter_donor_donations,
    filter_donor_responses,
    filter_patient_history,
)
from modules.patient import build_response_rows


def _render_empty_state(message: str) -> None:
    empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
    c_img, c_msg = st.columns([0.9, 3.6], vertical_alignment="center")
    if empty_img.exists():
        c_img.image(str(empty_img), width=120)
    with c_msg:
        st.info(message)


def render_history_page() -> None:
    user = require_auth()
    if not user:
        return

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    hist_img = IMAGES_DIR / "cartoon_history.jpg"
    if hist_img.exists():
        c_img.image(str(hist_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">History & Activity Timeline</h2>', unsafe_allow_html=True)
        st.caption(
            "Complete record history retrieved directly from the database—zero invented entries."
        )

    f1, f2, f3 = st.columns([2, 1.1, 1.1])
    search_q = f1.text_input("Search hospital, area, or blood group", placeholder="Search records...").strip().lower()
    date_from = f2.date_input("From Date", value=date.today() - timedelta(days=365))
    date_to = f3.date_input("To Date", value=date.today() + timedelta(days=30))

    if user.role in {"patient", "admin"}:
        status_filter = st.selectbox("Filter Request Status", options=["All"] + REQUEST_STATUSES)
        filtered = filter_patient_history(
            user.id,
            search_query=search_q,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
        )

        st.markdown(f"**Showing {len(filtered)} blood request record(s)**")
        if not filtered:
            _render_empty_state("No matching blood request records found in this date range.")
        else:
            for req in filtered:
                ver_lbl = " · Admin Verified" if req.is_verified_by_admin else ""
                with st.expander(
                    f"{req.required_date.isoformat()} · {req.required_blood_group} · {req.hospital_name} · {req.status}{ver_lbl}"
                ):
                    st.markdown(
                        f"**Patient:** {req.patient_name} · **Units:** {req.units_required} · "
                        f"**Priority:** {req.emergency_priority} · **Location:** {req.hospital_location}, {req.city}"
                    )
                    if req.additional_info:
                        st.write(f"Notes: {req.additional_info}")
                    responses = build_response_rows(req)
                    st.caption(f"Donor responses recorded: {len(responses)}")
                    for row in responses:
                        contact_note = (
                            f"{row['mobile']} · {row['email']}"
                            if row["contact_shared"]
                            else "Contact hidden (mutual consent pending)"
                        )
                        st.markdown(
                            f"- **{row['donor_name']}** ({row['blood_group']}) — "
                            f"{row['response_status']} · {row['responded_at']} · {contact_note}"
                        )
    else:
        tab_donations, tab_responses = st.tabs(["My Donation Records", "Request Responses"])

        with tab_donations:
            with st.expander("Add Voluntary Self-Reported Donation Record"):
                with st.form("hist_add_donation_form"):
                    c1, c2 = st.columns(2)
                    d_date = c1.date_input("Donation Date", max_value=date.today(), value=date.today())
                    d_status = c2.selectbox("Status", options=DONATION_RECORD_STATUSES, index=2)
                    d_loc = st.text_input("Hospital / Donation Center *", placeholder="e.g. City Central Blood Bank")
                    d_notes = st.text_input("Notes (optional)")
                    if st.form_submit_button("Save Record", type="primary"):
                        ok, msg = add_donation_history(user.id, d_date, d_loc, d_status, d_notes)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()

            st.caption(
                "Self-reported donation logs are personal records only and do not establish medical eligibility."
            )
            filtered_d = filter_donor_donations(
                user.id,
                search_query=search_q,
                date_from=date_from,
                date_to=date_to,
            )

            if not filtered_d:
                _render_empty_state("No donation records match your filter yet.")
            else:
                for rec in filtered_d:
                    col_l, col_r = st.columns([4.2, 0.9])
                    with col_l:
                        st.markdown(
                            f"""
                            <div class="rs-timeline-item">
                              <strong>{rec.donation_date.isoformat()}</strong> · {rec.donation_location} · {rec.donation_status}
                              <div style="font-size:0.84rem;color:#64748B;margin-top:0.2rem;">{rec.notes or 'Self-reported voluntary log'}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    if col_r.button("Delete", key=f"hist_del_{rec.id}", use_container_width=True):
                        delete_donation_record(rec.id, user.id)
                        st.rerun()

        with tab_responses:
            filtered_r = filter_donor_responses(
                user.id,
                search_query=search_q,
                date_from=date_from,
                date_to=date_to,
            )

            if not filtered_r:
                _render_empty_state("No accepted, declined, or cancelled request responses match your filters.")
            else:
                for resp, req_obj in filtered_r:
                    with st.expander(
                        f"{resp.responded_at.strftime('%Y-%m-%d')} · {req_obj.required_blood_group} · "
                        f"{req_obj.hospital_name} · Your Response: {resp.response_status}"
                    ):
                        st.markdown(
                            f"**Hospital:** {req_obj.hospital_name}, {req_obj.city} · "
                            f"**Request Status:** {req_obj.status} · **Required Date:** {req_obj.required_date.isoformat()}"
                        )
                        st.caption(
                            f"Contact sharing consent granted: {'Yes' if resp.consent_share_contact else 'No'}"
                        )
                        if resp.donor_message:
                            st.write(f"Your note: {resp.donor_message}")
