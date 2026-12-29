# RAKTASETU — Complete Healthcare & Blood Donation Platform (Python + Streamlit)

**Tagline:** Every Drop Connects a Life.

A complete, modular, pure **Python + Streamlit** blood donation and healthcare assistance platform backed by **SQLite** (local development) and configurable **PostgreSQL** (`DATABASE_URL` for online deployment), **SQLAlchemy**, **Folium**, **streamlit-folium**, **Geopy**, **Pandas**, **Plotly**, **Pillow**, and **OpenStreetMap / Overpass API**.

Zero React, JavaScript, TypeScript, Node.js, PHP, or paid APIs required for core local features.

---

## Key Modules & Capabilities

1. **Blood Donation & Matching** — Separate Patient and Donor dashboards, preliminary ABO/Rh discovery matching with Geopy distance calculation, availability toggles, contact-sharing consent, and request verification.
2. **ASK RAKTASETU (`pages/ask_raktasetu.py`, `modules/health_assistant.py`, `modules/knowledge_base.py`)** — Reliable chat-style healthcare FAQ backed by a curated, database-stored knowledge base with source references (WHO, NHS, American Red Cross) and dates. Includes automatic emergency symptom alerts and strict boundaries (never diagnoses, prescribes, or invents medical facts; no paid AI API required).
3. **FIND NEARBY MEDICAL HELP (`pages/find_doctors.py`, `modules/doctor_finder.py`, `modules/healthcare.py`)** — Discover general physicians, specialist doctors, hospitals, clinics, blood banks, diagnostic laboratories, and emergency facilities via the free **OpenStreetMap Overpass API** combined with the admin-managed local directory. Clearly distinguishes verified vs publicly listed (unverified) entries and never fabricates doctor names, phone numbers, ratings, availability, or opening hours.
4. **Unified Healthcare Map (`pages/live_donor_map.py`, `modules/map_service.py`)** — Folium + OpenStreetMap-compatible tiles with separate toggleable layers for Consenting Donors, Blood Requests, Hospitals, Blood Banks, Doctors & Clinics, and Diagnostic Laboratories, plus an embedded legend, privacy-safe popups (no phone/exact home address), and periodic DB refresh (`st.fragment`).
5. **MY RECORDS (`pages/my_records.py`, `modules/records.py`)** — Private local document storage (`uploads/user_documents/`) for blood test reports, donation certificates, and personal notes. Enforces strict file-extension, size (5 MB), magic-byte, UUID filename, path-traversal, and per-user ownership checks.
6. **Complete 12-Table Database Schema (`database/models.py`)** — `Users`, `UserProfiles`, `BloodRequests`, `DonorAvailability`, `RequestResponses`, `Notifications`, `DonationHistory`, `Hospitals`, `HealthcareProviders`, `MedicalKnowledge`, `UserDocuments`, and `Reports`.
7. **4 Roles with Access Control** — `patient`, `donor`, `healthcare_provider`, and `admin`.
8. **Admin Console (`pages/admin_dashboard.py`)** — Live database KPIs, Plotly charts, user & donor verification, request & hospital verification, **Healthcare Directory** management, **Knowledge Base** article management, and suspicious report review.
9. **14 Cohesive Flat 2D Cartoon Illustrations** — Clean, restrained styling (white background, dark navy typography, red accents, zero excessive animations).

---

## Quick Start in VS Code

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. (Optional) Configure PostgreSQL instead of local SQLite
# Copy .env.example to .env and set DATABASE_URL

# 4. (Optional) Load clearly labeled fictional demo accounts & data
# Never runs automatically on startup
python seed_demo.py

# 5. Run the application
streamlit run app.py
```

### Run the Automated Smoke Tests
```bash
python tests_smoke.py
```

---

## Important Privacy, Medical & Free-Service Notes

- **Preliminary Matching Only:** Blood group matching is NOT medical compatibility or donor eligibility certification. Final crossmatching and screening must be performed by authorized blood bank professionals.
- **ASK RAKTASETU Safety:** Educational information only. For medical emergencies, call emergency services immediately. Never rely on chat responses for diagnosis or prescriptions.
- **Free External Services & Rate Limits:** OpenStreetMap Nominatim geocoding and Overpass API lookups require internet connectivity and may impose public rate limits. If offline or rate-limited, RAKTASETU gracefully falls back to your local SQLite/PostgreSQL directory.
- **Document Privacy:** Uploaded documents are stored locally inside `uploads/user_documents/` with randomized filenames and strict owner-only access checks.
- **In-App Notifications:** Visible when RAKTASETU is open; SMS, email, and push alerts are NOT active unless an external provider is explicitly configured.
