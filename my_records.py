"""MY RECORDS — Private personal health documents, blood group summary, and record links."""

import streamlit as st

from config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    DOCUMENT_CATEGORIES,
    IMAGES_DIR,
    MAX_UPLOAD_MB,
)
from modules.authentication import require_auth
from modules.donor import list_donation_history
from modules.patient import get_patient_requests
from modules.profile import get_user_profile
from modules.records import (
    delete_user_document,
    list_user_documents,
    read_user_document_bytes,
    save_user_document,
)


def render_my_records_page() -> None:
    user = require_auth()
    if not user:
        return
    profile = get_user_profile(user.id)

    c_img, c_txt = st.columns([0.9, 4.1], vertical_alignment="center")
    rec_img = IMAGES_DIR / "cartoon_my_records.jpg"
    if rec_img.exists():
        c_img.image(str(rec_img), width=110)
    with c_txt:
        st.markdown('<h2 class="rs-page-title">My Records</h2>', unsafe_allow_html=True)
        st.caption(
            "Privately store voluntarily uploaded blood test reports, donation certificates, "
            "and personal health notes. Only your authenticated account can access these files."
        )

    st.info(
        "**Privacy & Safety Notice:** Uploaded files are stored locally in protected storage "
        "(`uploads/user_documents/`) and are never shared publicly. RAKTASETU does NOT "
        "automatically interpret lab results or diagnose conditions—always review medical reports "
        "with a qualified healthcare professional."
    )

    docs = list_user_documents(user.id)
    donations = list_donation_history(user.id)
    requests_list = get_patient_requests(user.id)
    completed_reqs = sum(1 for r in requests_list if r.status == "Completed")

    st.markdown(
        f"""
        <div class="rs-kpi-grid">
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Blood Group</div>
            <div class="rs-kpi-value accent">{profile.blood_group if profile else 'Set Profile'}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Uploaded Documents</div>
            <div class="rs-kpi-value">{len(docs)}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Donation Logs</div>
            <div class="rs-kpi-value">{len(donations)}</div>
          </div>
          <div class="rs-kpi-card">
            <div class="rs-kpi-label">Completed Requests</div>
            <div class="rs-kpi-value">{completed_reqs}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_docs, tab_donations, tab_requests = st.tabs(
        [
            f"Private Documents ({len(docs)})",
            f"Donation History ({len(donations)})",
            f"Blood Requests ({len(requests_list)})",
        ]
    )

    with tab_docs:
        with st.expander("Upload a Health Document / Blood Test Report", expanded=True):
            allowed_list = sorted(ext.lstrip(".") for ext in ALLOWED_UPLOAD_EXTENSIONS)
            with st.form("upload_doc_form"):
                u_file = st.file_uploader(
                    f"Select file ({', '.join(allowed_list).upper()} · max {MAX_UPLOAD_MB} MB)",
                    type=allowed_list,
                )
                u_cat = st.selectbox("Document Category", options=DOCUMENT_CATEGORIES)
                u_notes = st.text_input("Personal Notes (optional)", placeholder="e.g. Annual blood check")
                u_sub = st.form_submit_button("Upload Securely", type="primary")
            if u_sub:
                if u_file is None:
                    st.error("Please select a file before uploading.")
                else:
                    ok, msg = save_user_document(
                        user_id=user.id,
                        original_filename=u_file.name,
                        file_bytes=u_file.getvalue(),
                        category=u_cat,
                        notes=u_notes,
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        if not docs:
            empty_img = IMAGES_DIR / "cartoon_empty_state.jpg"
            if empty_img.exists():
                st.image(str(empty_img), width=110)
            st.info("No documents uploaded yet. Files you upload remain strictly private to your account.")
        else:
            for doc in docs:
                size_kb = max(1, round(doc.file_size_bytes / 1024))
                with st.container(border=True):
                    c_info, c_dl, c_del = st.columns([3.0, 1.1, 0.9], vertical_alignment="center")
                    with c_info:
                        st.markdown(f"**{doc.original_filename}** · {doc.category}")
                        st.caption(
                            f"{size_kb} KB · Uploaded {doc.uploaded_at.strftime('%Y-%m-%d %H:%M')}"
                            + (f" · Note: {doc.notes}" if doc.notes else "")
                        )
                    payload = read_user_document_bytes(doc.id, user.id)
                    if payload:
                        orig_name, mime, content_bytes = payload
                        c_dl.download_button(
                            "Download",
                            data=content_bytes,
                            file_name=orig_name,
                            mime=mime,
                            key=f"dl_doc_{doc.id}",
                            use_container_width=True,
                        )
                    else:
                        c_dl.caption("Missing file")
                    if c_del.button("Delete", key=f"del_doc_{doc.id}", use_container_width=True):
                        ok, msg = delete_user_document(doc.id, user.id)
                        st.success(msg) if ok else st.error(msg)
                        st.rerun()

    with tab_donations:
        if not donations:
            st.caption("No self-reported donation records yet. Add records from your Donor Dashboard or History page.")
        else:
            for rec in donations:
                st.markdown(
                    f"- **{rec.donation_date.isoformat()}** · {rec.donation_location} · {rec.donation_status}"
                    + (f" — {rec.notes}" if rec.notes else "")
                )

    with tab_requests:
        if not requests_list:
            st.caption("No blood requests created under your account yet.")
        else:
            for req in requests_list:
                st.markdown(
                    f"- **{req.required_date.isoformat()}** · **{req.required_blood_group}** ({req.units_required} unit(s)) · "
                    f"{req.hospital_name}, {req.city} · Status: {req.status}"
                )
