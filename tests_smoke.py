"""Automated smoke test script for RAKTASETU core workflows.

Runs against an isolated temporary SQLite database so your production data is untouched.
Execute with: python tests_smoke.py
"""

import os
import tempfile
from datetime import date, datetime, timedelta, timezone

# Point DATABASE_URL at a temporary file before importing app modules
_TMP_DIR = tempfile.mkdtemp(prefix="raktasetu_test_")
_TMP_DB = os.path.join(_TMP_DIR, "test_raktasetu.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"

from database.db import engine, init_db
from database.migrations import run_safe_migrations
from modules.admin import get_admin_metrics, get_public_platform_stats, toggle_user_active
from modules.authentication import authenticate_user, bootstrap_first_admin, register_user
from modules.donor import (
    add_donation_history,
    get_donor_all_responses,
    list_donation_history,
    respond_to_request,
    touch_donor_presence,
    update_donor_availability,
)
from modules.health_assistant import answer_question, detect_emergency
from modules.healthcare import add_provider, delete_provider, list_providers, set_provider_verification
from modules.history import (
    filter_donor_donations,
    filter_donor_responses,
    filter_patient_history,
)
from modules.knowledge_base import create_article, ensure_default_knowledge, list_articles
from modules.map_service import classify_presence, query_map_snapshot
from modules.matching import find_matching_donors, query_live_map_data
from modules.notifications import list_notifications, mark_all_read
from modules.patient import create_blood_request, get_patient_requests
from modules.profile import update_privacy_settings, upsert_user_profile
from modules.records import (
    delete_user_document,
    list_user_documents,
    read_user_document_bytes,
    save_user_document,
)
from modules.verification import (
    add_hospital,
    list_hospitals,
    set_donor_verification,
    set_hospital_verification,
    set_request_verification,
    submit_suspicious_report,
)


def run_all() -> None:
    init_db()
    assert run_safe_migrations(engine) == 0

    # 1. Admin bootstrap & registration
    ok, _, admin = bootstrap_first_admin("Admin", "admin@test.local", "+919111111100", "AdminPass1", "AdminPass1")
    assert ok and admin is not None
    ok, _, patient = register_user("Patient A", "pat@test.local", "+919111111101", "PatPass12", "PatPass12", "patient")
    assert ok and patient is not None
    ok, _, donor = register_user("Donor B", "don@test.local", "+919111111102", "DonPass12", "DonPass12", "donor")
    assert ok and donor is not None

    # Duplicate email prevented
    ok, _, _ = register_user("Dup", "pat@test.local", "+919111111199", "PatPass12", "PatPass12", "patient")
    assert not ok

    # 2. Authentication hash check
    assert authenticate_user("pat@test.local", "PatPass12")[0] is True
    assert authenticate_user("pat@test.local", "WrongPass1")[0] is False

    # 3. Profile completion (Age, Gender, Blood Group, Location)
    assert upsert_user_profile(
        patient.id, 30, "Male", "A+", "Deccan", "Pune", 18.5167, 73.8415, True, "Patient A", "+919111111101"
    )[0]
    assert upsert_user_profile(
        donor.id, 26, "Female", "O-", "Shivajinagar", "Pune", 18.5308, 73.8475, True, "Donor B", "+919111111102",
        donor_discovery_enabled=True, notify_in_app=True, consent_contact_sharing=True
    )[0]

    # 4. Hospital submission & admin verification
    assert add_hospital("Sahyadri Hospital", "Pune", "Deccan", "020-1234", 18.5162, 73.8404, patient.id)[0]
    hosp = list_hospitals()[0]
    assert not hosp.is_verified
    assert set_hospital_verification(hosp.id, admin.id, True)[0]
    assert list_hospitals(only_verified=True)[0].id == hosp.id

    # 5. Request creation, matching & notification
    ok, _, req, match_count = create_blood_request(
        patient.id, "A+", 2, "Patient A", "Sahyadri Hospital", "Deccan", "Pune",
        18.5162, 73.8404, "High", date.today() + timedelta(days=1), "Smoke test", 25, True
    )
    assert ok and req is not None and match_count == 1
    assert len(list_notifications(donor.id)) == 1

    # 6. Live donor map stats reflect real DB records
    map_data = query_live_map_data(18.5162, 73.8404, "Pune", 25, "A+")
    assert map_data["stats"]["available_donors_nearby"] == 1
    assert map_data["stats"]["matching_blood_group_donors"] == 1
    assert map_data["stats"]["verified_hospitals_nearby"] == 1

    # 7. Privacy toggle removes donor from discovery & clears coords if location disabled
    assert update_privacy_settings(donor.id, False, True, True, True)[0]
    assert len(find_matching_donors(req, 25, True)) == 0
    assert update_privacy_settings(donor.id, True, True, True, True)[0]

    # 8. Donor availability toggle
    assert update_donor_availability(donor.id, "Temporarily Unavailable", 25)[0]
    assert len(find_matching_donors(req, 25, True)) == 0
    assert update_donor_availability(donor.id, "Available", 25)[0]

    # 9. Accept request, notifications, history
    assert respond_to_request(req.id, donor.id, "Accepted", True, "On my way")[0]
    assert len(get_donor_all_responses(donor.id)) == 1
    assert add_donation_history(donor.id, date.today(), "City Bank", "Self-reported", "ok")[0]
    assert len(list_donation_history(donor.id)) == 1
    mark_all_read(donor.id)

    # 10. Suspicious report & admin verification
    assert submit_suspicious_report(req.id, donor.id, "Test flag", "Testing")[0]
    assert set_request_verification(req.id, True)[0]
    assert get_patient_requests(patient.id)[0].is_verified_by_admin is True

    # 11. Public & admin stats match DB
    assert get_public_platform_stats()["registered_users"] == 3
    assert get_admin_metrics()["verified_hospitals"] == 1
    assert toggle_user_active(donor.id, admin.id)[0]
    assert get_public_platform_stats()["registered_users"] == 2

    # 12. Verify donor presence classification, Blood Bank facility type, donor verification & map_service
    assert classify_presence("Available", True, True, datetime.now(timezone.utc)) == "Available"
    assert classify_presence("Available", True, True, datetime.now(timezone.utc) - timedelta(hours=3)) == "Recently active"
    assert classify_presence("Temporarily Unavailable", True, True, datetime.now(timezone.utc)) == "Offline"
    assert classify_presence("Available", False, True, datetime.now(timezone.utc)) == "Offline"

    assert toggle_user_active(donor.id, admin.id)[0]  # Re-activate donor
    touch_donor_presence(donor.id)
    assert set_donor_verification(donor.id, True)[0]
    assert add_hospital(
        "Red Cross Blood Bank", "Pune", "Camp", "020-5555", 18.5190, 73.8780, admin.id, facility_type="Blood Bank"
    )[0]
    bb = [h for h in list_hospitals() if h.facility_type == "Blood Bank"][0]
    assert set_hospital_verification(bb.id, admin.id, True)[0]

    snap = query_map_snapshot(
        18.5162,
        73.8404,
        "Pune",
        25,
        "A+",
        available_only=True,
        verified_donors_only=True,
        show_hospitals=True,
        show_blood_banks=True,
    )
    assert snap["stats"]["available_live_donors"] == 1
    assert snap["stats"]["verified_hospitals_nearby"] == 1
    assert snap["stats"]["verified_blood_banks_nearby"] == 1

    # History service filters
    assert len(filter_patient_history(patient.id, search_query="Sahyadri")) == 1
    assert len(filter_donor_donations(donor.id, search_query="City Bank")) == 1
    assert len(filter_donor_responses(donor.id, search_query="Accepted")) == 1

    # 13. Healthcare Provider role, Directory CRUD, Knowledge Base, Ask Raktasetu & Private Documents
    ok, _, prov_user = register_user(
        "Clinic Coord", "prov@test.local", "+919111111103", "ProvPass12", "ProvPass12", "healthcare_provider"
    )
    assert ok and prov_user is not None
    assert add_provider(
        "Care Clinic", "Clinic", "MG Road", "Pune", phone="020-2222", latitude=18.5150, longitude=73.8560,
        submitted_by_user_id=prov_user.id,
    )[0]
    prov_entry = list_providers(category="Clinic", city_filter="Pune")[0]
    assert not prov_entry["is_verified"]
    assert set_provider_verification(prov_entry["db_id"], admin.id, True)[0]
    assert list_providers(category="Clinic", only_verified=True)[0]["is_verified"] is True

    # Unified map includes Doctors & Clinics layer
    snap_full = query_map_snapshot(
        18.5162, 73.8404, "Pune", 25, "A+", show_doctors=True, show_labs=True
    )
    assert snap_full["stats"]["doctors_nearby"] == 1

    # Knowledge Base & Ask Raktasetu
    seeded = ensure_default_knowledge()
    assert seeded >= 12
    assert len(list_articles(category="Blood Groups")) >= 2
    assert detect_emergency("severe chest pain and difficulty breathing") is True
    assert answer_question("chest pain")["kind"] == "emergency"
    assert answer_question("What are platelets?")["kind"] == "answer"
    assert answer_question("diagnose my symptoms")["kind"] == "medical_consult"
    assert create_article(
        "Smoke Article", "General Health Information", "Test question?",
        "Factual educational test answer with adequate length.", "WHO Test", "2026-01-01"
    )[0]

    # Private document vault & strict ownership enforcement
    ok_doc, _ = save_user_document(
        patient.id, "blood_note.txt", b"Personal note sample", "Personal Health Record", "Test"
    )
    assert ok_doc is True
    docs = list_user_documents(patient.id)
    assert len(docs) == 1
    assert read_user_document_bytes(docs[0].id, patient.id) is not None
    # Cross-user access must be denied!
    assert read_user_document_bytes(docs[0].id, donor.id) is None
    assert delete_user_document(docs[0].id, donor.id)[0] is False
    assert delete_user_document(docs[0].id, patient.id)[0] is True
    assert delete_provider(prov_entry["db_id"])[0] is True

    # 14. Verify persistence on new engine connection
    engine.dispose()
    assert get_admin_metrics()["total_users"] == 4

    print("ALL 14 END-TO-END RAKTASETU SMOKE TEST GROUPS PASSED.")


if __name__ == "__main__":
    run_all()
