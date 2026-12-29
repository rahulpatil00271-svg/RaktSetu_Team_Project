"""Optional sample demo-data generator for local testing of RAKTASETU.

Usage:
    python seed_demo.py

This script never runs automatically on startup and never overwrites existing records.
Random strong passwords are generated per demo account and printed once to stdout,
or you may set RAKTASETU_DEMO_PASSWORD in your environment before running.
"""

import os
import secrets
from datetime import date, timedelta

from database.db import get_db, init_db
from database.models import (
    BloodRequests,
    DonationHistory,
    DonorAvailability,
    HealthcareProviders,
    Hospitals,
    UserProfiles,
    Users,
)
from modules.knowledge_base import ensure_default_knowledge
from modules.matching import find_matching_donors
from modules.notifications import create_match_notifications
from utils.security import hash_password


def _demo_password() -> str:
    env_pw = os.environ.get("RAKTASETU_DEMO_PASSWORD", "").strip()
    if len(env_pw) >= 8:
        return env_pw
    return f"Rk!{secrets.token_urlsafe(8)}9"


def seed() -> None:
    init_db()
    with get_db() as db:
        if db.query(Users).count() > 0:
            print("Database already contains users. Skipping demo seed to preserve your data.")
            return

        admin_pw = _demo_password()
        patient_pw = _demo_password()
        donor_pw = _demo_password()

        admin = Users(
            full_name="RAKTASETU Admin",
            email="admin@raktasetu.local",
            mobile_number="+919000000001",
            password_hash=hash_password(admin_pw),
            role="admin",
            is_active=True,
        )
        patient = Users(
            full_name="Aarav Deshmukh",
            email="patient@raktasetu.local",
            mobile_number="+919000000002",
            password_hash=hash_password(patient_pw),
            role="patient",
            is_active=True,
        )
        donor1 = Users(
            full_name="Meera Kulkarni",
            email="donor.meera@raktasetu.local",
            mobile_number="+919000000003",
            password_hash=hash_password(donor_pw),
            role="donor",
            is_active=True,
        )
        donor2 = Users(
            full_name="Rohan Nair",
            email="donor.rohan@raktasetu.local",
            mobile_number="+919000000004",
            password_hash=hash_password(donor_pw),
            role="donor",
            is_active=True,
        )
        donor3 = Users(
            full_name="Priya Joshi",
            email="donor.priya@raktasetu.local",
            mobile_number="+919000000005",
            password_hash=hash_password(donor_pw),
            role="donor",
            is_active=True,
        )
        provider_user = Users(
            full_name="Demo Clinic Coordinator",
            email="provider.demo@raktasetu.local",
            mobile_number="+919000000006",
            password_hash=hash_password(donor_pw),
            role="healthcare_provider",
            is_active=True,
        )
        db.add_all([admin, patient, donor1, donor2, donor3, provider_user])
        db.flush()

        db.add_all(
            [
                UserProfiles(
                    user_id=patient.id,
                    age=31,
                    gender="Male",
                    blood_group="A+",
                    location_label="Deccan Gymkhana",
                    city="Pune",
                    latitude=18.5167,
                    longitude=73.8415,
                    location_consent=True,
                    consent_contact_sharing=True,
                ),
                UserProfiles(
                    user_id=donor1.id,
                    age=26,
                    gender="Female",
                    blood_group="O-",
                    location_label="Shivajinagar",
                    city="Pune",
                    latitude=18.5308,
                    longitude=73.8475,
                    location_consent=True,
                    consent_contact_sharing=True,
                ),
                UserProfiles(
                    user_id=donor2.id,
                    age=29,
                    gender="Male",
                    blood_group="A+",
                    location_label="Kothrud",
                    city="Pune",
                    latitude=18.5074,
                    longitude=73.8077,
                    location_consent=True,
                    consent_contact_sharing=True,
                ),
                UserProfiles(
                    user_id=donor3.id,
                    age=24,
                    gender="Female",
                    blood_group="O+",
                    location_label="Viman Nagar",
                    city="Pune",
                    latitude=18.5679,
                    longitude=73.9143,
                    location_consent=True,
                    consent_contact_sharing=True,
                ),
            ]
        )

        db.add_all(
            [
                DonorAvailability(donor_user_id=donor1.id, status="Available", max_distance_km=25),
                DonorAvailability(donor_user_id=donor2.id, status="Available", max_distance_km=10),
                DonorAvailability(donor_user_id=donor3.id, status="Available", max_distance_km=25),
            ]
        )

        db.add(
            DonationHistory(
                donor_user_id=donor1.id,
                donation_date=date.today() - timedelta(days=140),
                donation_location="City Central Blood Bank, Pune",
                donation_status="Self-reported",
                notes="Routine voluntary blood donation camp.",
            )
        )

        hosp = Hospitals(
            name="Sahyadri Speciality Hospital",
            city="Pune",
            address_area="Deccan Gymkhana",
            contact_number="020-67215000",
            latitude=18.5162,
            longitude=73.8404,
            is_verified=True,
            verified_by_admin_id=admin.id,
        )
        db.add(hosp)
        db.flush()

        req = BloodRequests(
            patient_user_id=patient.id,
            hospital_id=hosp.id,
            required_blood_group="A+",
            units_required=2,
            patient_name="Aarav Deshmukh",
            hospital_name=hosp.name,
            hospital_location="Deccan Gymkhana",
            city="Pune",
            latitude=18.5162,
            longitude=73.8404,
            emergency_priority="High",
            required_date=date.today() + timedelta(days=1),
            additional_info="Whole blood request for scheduled procedure (demo sample).",
            status="Donor Found",
            contact_sharing_consent=True,
        )
        db.add(req)
        db.flush()
        req_id = req.id

        db.add_all(
            [
                HealthcareProviders(
                    name="Deccan Community Clinic (Demo)",
                    category="Clinic",
                    address="FC Road, Deccan Gymkhana",
                    city="Pune",
                    latitude=18.5196,
                    longitude=73.8412,
                    phone=None,
                    source="Demo Seed Record",
                    is_verified=False,
                    notes="Clearly labeled fictional demo entry for local testing.",
                ),
                HealthcareProviders(
                    name="Shivajinagar Diagnostic Lab (Demo)",
                    category="Diagnostic Laboratory",
                    address="JM Road, Shivajinagar",
                    city="Pune",
                    latitude=18.5268,
                    longitude=73.8482,
                    phone=None,
                    source="Demo Seed Record",
                    is_verified=False,
                    notes="Clearly labeled fictional demo entry for local testing.",
                ),
            ]
        )

    ensure_default_knowledge()
    with get_db() as db:
        req_obj = db.query(BloodRequests).filter(BloodRequests.id == req_id).first()
    if req_obj:
        matches = find_matching_donors(req_obj, max_distance_km=25, only_available=True)
        create_match_notifications(req_obj, matches)

    print("Sample demo data created successfully (all accounts clearly marked as DEMO).")
    print(f"  Admin    : admin@raktasetu.local         | Password: {admin_pw}")
    print(f"  Patient  : patient@raktasetu.local       | Password: {patient_pw}")
    print(f"  Donor 1  : donor.meera@raktasetu.local   | Password: {donor_pw}")
    print(f"  Donor 2  : donor.rohan@raktasetu.local   | Password: {donor_pw}")
    print(f"  Donor 3  : donor.priya@raktasetu.local   | Password: {donor_pw}")
    print(f"  Provider : provider.demo@raktasetu.local | Password: {donor_pw}")
    print("Note: Change or remove demo accounts before deploying publicly.")


if __name__ == "__main__":
    seed()
