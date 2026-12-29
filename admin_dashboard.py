"""Upgraded Admin Dashboard with cartoon shield, 8 live DB KPIs, and request/hospital verification."""

import pandas as pd
import plotly.express as px
import streamlit as st

from config import (
    FACILITY_TYPES,
    IMAGES_DIR,
    KNOWLEDGE_CATEGORIES,
    PROVIDER_CATEGORIES,
    REQUEST_STATUSES,
)
from modules.admin import (
    get_admin_metrics,
    get_users_dataframe,
    list_all_reports,
    list_all_requests,
    resolve_report,
    toggle_user_active,
    update_request_status_admin,
)
from modules.authentication import require_auth
from modules.healthcare import (
    add_provider,
    delete_provider,
    list_providers,
    set_provider_verification,
)
from modules.knowledge_base import (
    create_article,
    delete_article,
    list_articles,
    toggle_article_active,
)
from modules.verification import (
    add_hospital,
    list_hospitals,
    set_donor_verification,
    set_hospital_verification,
    set_request_verification,
)


def render_admin_dashboard() -> None:
    user = require_auth(allowed_roles={"admin"})
    if not user:
        return

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    adm_img = IMAGES_DIR / "cartoon_admin.jpg"
    if adm_img.exists():
        c_img.image(str(adm_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">Administrator Console</h2>', unsafe_allow_html=True)
        st.caption(
            "Real-time database overview for user management, blood request verification, "
            "hospital verification, and suspicious report resolution."
        )

    metrics = get_admin_metrics()
    st.markdown(
        f"""
        <div class="rs-kpi-grid">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Registered Users</div>
            <div class="rs-kpi-value">{metrics['total_users']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Total Donors</div>
            <div class="rs-kpi-value">{metrics['total_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Total Patients</div>
            <div class="rs-kpi-value">{metrics['total_patients']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Available Donors</div>
            <div class="rs-kpi-value accent">{metrics['available_donors']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Active Blood Requests</div>
            <div class="rs-kpi-value accent">{metrics['active_requests']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Completed Requests</div>
            <div class="rs-kpi-value">{metrics['completed_requests']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Hospitals</div>
            <div class="rs-kpi-value">{metrics['total_hospitals']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Healthcare Providers</div>
            <div class="rs-kpi-value">{metrics['healthcare_providers']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Pending Verification</div>
            <div class="rs-kpi-value">{metrics['pending_verification']}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Reported Requests</div>
            <div class="rs-kpi-value">{metrics['reported_requests']}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_overview, tab_users, tab_requests, tab_hospitals, tab_providers, tab_kb, tab_reports = st.tabs(
        [
            "Activity & Charts",
            "Manage Users",
            "Verify Requests",
            "Hospitals",
            "Healthcare Directory",
            "Knowledge Base",
            "Reports",
        ]
    )

    with tab_overview:
        all_reqs = list_all_requests()
        if all_reqs:
            df = pd.DataFrame(
                [
                    {
                        "Status": r.status,
                        "Blood Group": r.required_blood_group,
                        "Priority": r.emergency_priority,
                    }
                    for r in all_reqs
                ]
            )
            c1, c2 = st.columns(2)
            with c1:
                fig_status = px.bar(
                    df.groupby("Status", as_index=False).size().rename(columns={"size": "Count"}),
                    x="Status",
                    y="Count",
                    title="Requests by Status",
                    color_discrete_sequence=["#0F172A"],
                )
                fig_status.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=320)
                st.plotly_chart(fig_status, use_container_width=True)
            with c2:
                fig_bg = px.bar(
                    df.groupby("Blood Group", as_index=False).size().rename(columns={"size": "Count"}),
                    x="Blood Group",
                    y="Count",
                    title="Requests by Blood Group",
                    color_discrete_sequence=["#DC2626"],
                )
                fig_bg.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=320)
                st.plotly_chart(fig_bg, use_container_width=True)
        else:
            st.info("No blood requests exist in the database yet. Charts populate automatically from live requests.")

    with tab_users:
        df_users = get_users_dataframe()
        if df_users.empty:
            st.info("No registered users yet.")
        else:
            st.dataframe(df_users, use_container_width=True, hide_index=True)
            col_sel, col_btn, col_ver = st.columns([2.6, 1.1, 1.2])
            user_ids = df_users["ID"].tolist()
            selected_id = col_sel.selectbox(
                "Select User Account",
                options=user_ids,
                format_func=lambda uid: f"#{uid} — {df_users.loc[df_users['ID'] == uid, 'Name'].values[0]}",
            )
            sel_row = df_users.loc[df_users["ID"] == selected_id].iloc[0]
            if col_btn.button("Toggle Active", use_container_width=True):
                ok, msg = toggle_user_active(int(selected_id), user.id)
                st.success(msg) if ok else st.error(msg)
                st.rerun()
            if sel_row["Role"] == "Donor":
                is_ver_donor = sel_row.get("Verified Donor") == "Yes"
                ver_lbl = "Unverify Donor" if is_ver_donor else "Verify Donor"
                if col_ver.button(ver_lbl, use_container_width=True):
                    ok, msg = set_donor_verification(int(selected_id), not is_ver_donor)
                    st.success(msg) if ok else st.error(msg)
                    st.rerun()
            else:
                col_ver.caption("Verification applies to donors only.")

    with tab_requests:
        all_reqs = list_all_requests()
        if not all_reqs:
            st.info("No blood requests to review.")
        else:
            for req in all_reqs:
                flag = " · FLAGGED" if req.is_flagged_suspicious else ""
                ver = " · Admin Verified" if req.is_verified_by_admin else " · Unverified"
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([2.7, 1.3, 0.9, 1.0])
                    c1.markdown(
                        f"**#{req.id} · {req.required_blood_group}** ({req.units_required} unit(s)) — "
                        f"{req.hospital_name}, {req.city}{ver}{flag}"
                    )
                    c1.caption(
                        f"Patient: {req.patient_name} · Priority: {req.emergency_priority} · "
                        f"Date: {req.required_date.isoformat()}"
                    )
                    new_stat = c2.selectbox(
                        "Status",
                        options=REQUEST_STATUSES,
                        index=REQUEST_STATUSES.index(req.status) if req.status in REQUEST_STATUSES else 0,
                        key=f"adm_stat_{req.id}",
                        label_visibility="collapsed",
                    )
                    if c3.button("Update", key=f"adm_upd_{req.id}", use_container_width=True):
                        ok, msg = update_request_status_admin(req.id, new_stat)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()
                    ver_btn_lbl = "Unverify" if req.is_verified_by_admin else "Verify"
                    if c4.button(ver_btn_lbl, key=f"adm_ver_{req.id}", use_container_width=True):
                        ok, msg = set_request_verification(req.id, not req.is_verified_by_admin)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()

    with tab_hospitals:
        with st.expander("Add Hospital / Blood Bank"):
            with st.form("add_hospital_form"):
                h1, h2, h3 = st.columns([2, 1.4, 1.1])
                h_name = h1.text_input("Facility Name *")
                h_city = h2.text_input("City *")
                h_type = h3.selectbox("Facility Type *", options=FACILITY_TYPES)
                h_area = st.text_input("Address / Area *")
                h_contact = st.text_input("Official Desk Contact (optional)")
                c_lat, c_lon = st.columns(2)
                h_lat = c_lat.number_input("Latitude (optional)", min_value=-90.0, max_value=90.0, value=0.0, format="%.4f")
                h_lon = c_lon.number_input("Longitude (optional)", min_value=-180.0, max_value=180.0, value=0.0, format="%.4f")
                add_sub = st.form_submit_button("Add Facility", type="primary")
            if add_sub:
                ok, msg = add_hospital(
                    h_name,
                    h_city,
                    h_area,
                    h_contact,
                    latitude=h_lat if (h_lat != 0.0 or h_lon != 0.0) else None,
                    longitude=h_lon if (h_lat != 0.0 or h_lon != 0.0) else None,
                    submitted_by_user_id=user.id,
                    facility_type=h_type,
                )
                st.success(msg) if ok else st.error(msg)
                st.rerun()

        hospitals = list_hospitals()
        if not hospitals:
            st.info("No hospitals or blood banks registered yet.")
        else:
            for hosp in hospitals:
                c1, c2 = st.columns([4, 1.4])
                status_lbl = "Verified" if hosp.is_verified else "Pending Verification"
                ftype = hosp.facility_type or "Hospital"
                c1.markdown(f"**{hosp.name}** · {ftype} · {hosp.city} · {status_lbl}")
                c1.caption(f"Area: {hosp.address_area} · Contact: {hosp.contact_number or 'Not listed'}")
                if hosp.registration_notes:
                    c1.caption(f"Submission note: {hosp.registration_notes}")
                btn_lbl = "Revoke" if hosp.is_verified else f"Verify {ftype}"
                if c2.button(btn_lbl, key=f"ver_h_{hosp.id}", use_container_width=True):
                    ok, msg = set_hospital_verification(hosp.id, user.id, not hosp.is_verified)
                    st.success(msg) if ok else st.error(msg)
                    st.rerun()
                st.divider()

    with tab_providers:
        with st.expander("Add Verified Healthcare Provider / Doctor / Lab"):
            with st.form("admin_add_provider"):
                p1, p2 = st.columns([2, 1.3])
                pr_name = p1.text_input("Provider Name *")
                pr_cat = p2.selectbox("Category *", options=PROVIDER_CATEGORIES)
                p3, p4 = st.columns([2, 1.2])
                pr_addr = p3.text_input("Address / Area *")
                pr_city = p4.text_input("City *")
                p5, p6 = st.columns(2)
                pr_phone = p5.text_input("Public Phone (optional)")
                pr_web = p6.text_input("Website (optional)")
                p7, p8 = st.columns(2)
                pr_lat = p7.number_input("Lat (optional)", min_value=-90.0, max_value=90.0, value=0.0, format="%.4f", key="adm_pr_lat")
                pr_lon = p8.number_input("Lon (optional)", min_value=-180.0, max_value=180.0, value=0.0, format="%.4f", key="adm_pr_lon")
                pr_ver = st.checkbox("Mark as verified immediately", value=True)
                pr_sub = st.form_submit_button("Save Provider", type="primary")
            if pr_sub:
                ok, msg = add_provider(
                    name=pr_name,
                    category=pr_cat,
                    address=pr_addr,
                    city=pr_city,
                    phone=pr_phone,
                    website=pr_web,
                    latitude=pr_lat if (pr_lat != 0.0 or pr_lon != 0.0) else None,
                    longitude=pr_lon if (pr_lat != 0.0 or pr_lon != 0.0) else None,
                    submitted_by_user_id=user.id,
                    is_verified=pr_ver,
                    source="Admin Verified Directory",
                )
                st.success(msg) if ok else st.error(msg)
                st.rerun()

        providers = list_providers(category="All", only_verified=False)
        if not providers:
            st.info("No healthcare directory entries yet.")
        else:
            for prov in providers:
                c1, c2, c3 = st.columns([3.5, 1.2, 0.8])
                st_lbl = "Verified" if prov["is_verified"] else "Pending"
                c1.markdown(f"**{prov['name']}** · {prov['category']} · {prov['city']} · {st_lbl}")
                c1.caption(f"{prov['address']} · Phone: {prov['phone'] or 'Not listed'} · Source: {prov['source']}")
                v_lbl = "Revoke" if prov["is_verified"] else "Verify"
                if c2.button(v_lbl, key=f"adm_pver_{prov['db_id']}", use_container_width=True):
                    ok, msg = set_provider_verification(prov["db_id"], user.id, not prov["is_verified"])
                    st.success(msg) if ok else st.error(msg)
                    st.rerun()
                if c3.button("Delete", key=f"adm_pdel_{prov['db_id']}", use_container_width=True):
                    ok, msg = delete_provider(prov["db_id"])
                    st.success(msg) if ok else st.error(msg)
                    st.rerun()
                st.divider()

    with tab_kb:
        st.caption(
            f"Active ASK RAKTASETU Knowledge Base articles: {metrics['knowledge_articles']}. "
            "Every article must include a real, verifiable source reference."
        )
        with st.expander("Add Knowledge Base Article"):
            with st.form("admin_add_kb"):
                k1, k2 = st.columns([2, 1.2])
                kb_title = k1.text_input("Article Title *")
                kb_cat = k2.selectbox("Topic Category *", options=KNOWLEDGE_CATEGORIES)
                kb_q = st.text_input("Question *")
                kb_a = st.text_area("Factual Educational Answer *")
                k3, k4, k5 = st.columns([1.8, 1.8, 1])
                kb_src = k3.text_input("Source Name * (e.g. WHO / NHS / Red Cross)")
                kb_url = k4.text_input("Source URL (optional, https://...)")
                kb_date = k5.text_input("Source Date *", value="2026-01-01")
                kb_kw = st.text_input("Search Keywords (space-separated)")
                kb_sub = st.form_submit_button("Publish Article", type="primary")
            if kb_sub:
                ok, msg = create_article(kb_title, kb_cat, kb_q, kb_a, kb_src, kb_date, kb_url, kb_kw)
                st.success(msg) if ok else st.error(msg)
                st.rerun()

        articles = list_articles(category="All", include_inactive=True)
        for art in articles:
            c1, c2, c3 = st.columns([3.5, 1.0, 0.8])
            state_lbl = "Published" if art.is_active else "Hidden"
            c1.markdown(f"**{art.title}** · {art.category} · {state_lbl}")
            c1.caption(f"Source: {art.source_name} ({art.published_date})")
            if c2.button("Hide" if art.is_active else "Publish", key=f"kb_tog_{art.id}", use_container_width=True):
                ok, msg = toggle_article_active(art.id)
                st.success(msg) if ok else st.error(msg)
                st.rerun()
            if c3.button("Delete", key=f"kb_del_{art.id}", use_container_width=True):
                ok, msg = delete_article(art.id)
                st.success(msg) if ok else st.error(msg)
                st.rerun()
            st.divider()

    with tab_reports:
        reports = list_all_reports()
        if not reports:
            st.info("No suspicious request reports submitted.")
        else:
            for rep in reports:
                with st.container(border=True):
                    st.markdown(
                        f"**Report #{rep.id}** · Request #{rep.request_id} · Status: {rep.status}"
                    )
                    st.write(f"Reason: {rep.reason}")
                    if rep.details:
                        st.caption(rep.details)
                    c1, c2, c3 = st.columns([2, 1.5, 1])
                    notes = c1.text_input(
                        "Admin Notes",
                        value=rep.admin_notes or "",
                        key=f"rep_note_{rep.id}",
                    )
                    next_status = c2.selectbox(
                        "Resolution",
                        options=["Open", "Reviewing", "Resolved", "Dismissed"],
                        index=["Open", "Reviewing", "Resolved", "Dismissed"].index(rep.status)
                        if rep.status in {"Open", "Reviewing", "Resolved", "Dismissed"}
                        else 0,
                        key=f"rep_next_{rep.id}",
                    )
                    clear_flag = st.checkbox("Clear suspicious flag on request", key=f"clr_{rep.id}")
                    if c3.button("Save", key=f"rep_save_{rep.id}", use_container_width=True):
                        ok, msg = resolve_report(rep.id, next_status, notes, clear_flag)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()
