"""Upgraded In-App Notification Centre page with illustration and category tabs."""

import streamlit as st

from config import IMAGES_DIR, NOTIFICATION_DISCLAIMER
from modules.authentication import require_auth
from modules.donor import respond_to_request
from modules.notifications import (
    list_notifications,
    mark_all_read,
    mark_notification_read,
)

_CATEGORY_ICON = {
    "match_alert": "🩸",
    "response_update": "✅",
    "request_update": "🔔",
    "verification": "🛡️",
}


def render_notifications_page() -> None:
    user = require_auth()
    if not user:
        return

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    notif_img = IMAGES_DIR / "cartoon_notifications.jpg"
    if notif_img.exists():
        c_img.image(str(notif_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">Notification Centre</h2>', unsafe_allow_html=True)
        st.caption("All alerts are generated from real database events.")

    st.info(NOTIFICATION_DISCLAIMER)

    all_notifs = list_notifications(user.id)
    new_list = [n for n in all_notifs if not n.is_read]
    read_list = [n for n in all_notifs if n.is_read]
    alerts_list = [n for n in all_notifs if n.category == "match_alert"]
    accepted_list = [n for n in all_notifs if n.category == "response_update"]
    updates_list = [n for n in all_notifs if n.category in {"request_update", "verification"}]

    head_l, head_r = st.columns([3, 1])
    head_l.markdown(
        f"**{len(new_list)} unread** · {len(all_notifs)} total notification(s)"
    )
    if head_r.button("Mark All Read", use_container_width=True, disabled=not new_list):
        mark_all_read(user.id)
        st.rerun()

    t_new, t_alerts, t_acc, t_upd, t_read = st.tabs(
        [
            f"New ({len(new_list)})",
            f"Match Alerts ({len(alerts_list)})",
            f"Responses ({len(accepted_list)})",
            f"Status Updates ({len(updates_list)})",
            f"Read ({len(read_list)})",
        ]
    )

    def _render_cards(items):
        if not items:
            st.caption("No notifications in this section.")
            return
        for n in items:
            icon = _CATEGORY_ICON.get(n.category, "🔔")
            meta_parts = []
            if n.required_blood_group:
                meta_parts.append(f"Blood Group: {n.required_blood_group}")
            if n.approximate_location:
                meta_parts.append(f"Area: {n.approximate_location}")
            if n.emergency_priority:
                meta_parts.append(f"Priority: {n.emergency_priority}")
            if n.required_date_str:
                meta_parts.append(f"Date: {n.required_date_str}")

            with st.container(border=True):
                st.markdown(f"**{icon} {n.title}**")
                if meta_parts:
                    st.caption(" · ".join(meta_parts))
                st.write(n.message)
                st.caption(n.created_at.strftime("%Y-%m-%d %H:%M UTC"))

                cols = st.columns(4)
                if not n.is_read:
                    if cols[0].button("Mark Read", key=f"mr_{n.id}", use_container_width=True):
                        mark_notification_read(n.id, user.id)
                        st.rerun()
                if n.request_id:
                    if cols[1].button("View Details", key=f"vr_{n.id}", use_container_width=True):
                        st.session_state["current_page"] = (
                            "my_requests" if user.role == "patient" else "donor_dashboard"
                        )
                        st.rerun()
                if user.role == "donor" and n.category == "match_alert" and n.request_id:
                    if cols[2].button("Accept", type="primary", key=f"na_{n.id}", use_container_width=True):
                        ok, msg = respond_to_request(
                            n.request_id, user.id, "Accepted", consent_share_contact=True
                        )
                        mark_notification_read(n.id, user.id)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()
                    if cols[3].button("Decline", key=f"nd_{n.id}", use_container_width=True):
                        ok, msg = respond_to_request(n.request_id, user.id, "Declined", False)
                        mark_notification_read(n.id, user.id)
                        st.info(msg) if ok else st.error(msg)
                        st.rerun()

    with t_new:
        _render_cards(new_list)
    with t_alerts:
        _render_cards(alerts_list)
    with t_acc:
        _render_cards(accepted_list)
    with t_upd:
        _render_cards(updates_list)
    with t_read:
        _render_cards(read_list)
