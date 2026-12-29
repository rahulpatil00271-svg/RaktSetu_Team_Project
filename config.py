"""Central configuration constants for the RAKTASETU application.

Supports persistent local SQLite by default and hosted PostgreSQL via the
DATABASE_URL environment variable (e.g., from a .env file or hosting secrets).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _resolve_database_url() -> str:
    raw = os.environ.get("DATABASE_URL", "").strip()
    if not raw:
        return f"sqlite:///{DATA_DIR / 'raktasetu.db'}"
    # Normalize common hosted PostgreSQL URL prefix ("postgres://") for SQLAlchemy 2.x
    if raw.startswith("postgres://"):
        raw = "postgresql+psycopg2://" + raw[len("postgres://") :]
    elif raw.startswith("postgresql://") and "+psycopg2" not in raw:
        raw = "postgresql+psycopg2://" + raw[len("postgresql://") :]
    return raw


DATABASE_URL = _resolve_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")
IS_POSTGRES = DATABASE_URL.startswith("postgresql")

# Optional Google Maps API key (never required; OpenStreetMap/Folium is default & free)
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()

ASSETS_DIR = BASE_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
STYLES_DIR = ASSETS_DIR / "styles"

APP_NAME = "RAKTASETU"
APP_TAGLINE = "Every Drop Connects a Life."
APP_HEADING = "A Small Act Can Save a Life."

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]

GENDERS = ["Female", "Male", "Non-binary", "Prefer not to say"]

DISTANCE_FILTERS_KM = [5, 10, 25, 50]

PRIORITY_LEVELS = ["Critical", "High", "Standard"]

REQUEST_STATUSES = [
    "Pending",
    "Donor Found",
    "Accepted",
    "Completed",
    "Cancelled",
]

AVAILABILITY_STATUSES = [
    "Available",
    "Temporarily Unavailable",
]

DONATION_RECORD_STATUSES = [
    "Completed",
    "Deferred",
    "Self-reported",
]

# Preliminary red-cell ABO/Rh donor-discovery lookup ONLY.
# Clinical compatibility depends on crossmatching, antibody screening,
# blood component type, and hospital testing by authorized professionals.
PRELIMINARY_COMPATIBLE_DONORS = {
    "O-": ["O-"],
    "O+": ["O-", "O+"],
    "A-": ["O-", "A-"],
    "A+": ["O-", "O+", "A-", "A+"],
    "B-": ["O-", "B-"],
    "B+": ["O-", "O+", "B-", "B+"],
    "AB-": ["O-", "A-", "B-", "AB-"],
    "AB+": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
}

MEDICAL_DISCLAIMER = (
    "Preliminary donor discovery only. Blood group matching shown here does NOT "
    "certify medical compatibility or donor eligibility. Final compatibility, "
    "crossmatching, and health screening must be confirmed by authorized blood "
    "bank professionals."
)

NOTIFICATION_DISCLAIMER = (
    "In-app notifications are visible when RAKTASETU is open and do not guarantee "
    "an immediate real-world emergency alert when the application is closed. "
    "Always coordinate directly with hospital blood banks in life-threatening emergencies."
)

LOCATION_PRIVACY_NOTE = (
    "Coordinates are stored only with your explicit consent. Public maps show "
    "approximate locations only (never exact home addresses) and do not continuously "
    "track users."
)

DEFAULT_MAP_CENTER = (18.5204, 73.8567)
PUBLIC_COORD_DECIMALS = 2

FACILITY_TYPES = ["Hospital", "Blood Bank"]

# Donor presence classification thresholds (periodic DB refresh, NOT continuous GPS tracking)
LIVE_ACTIVE_MINUTES = 15
RECENTLY_ACTIVE_HOURS = 24
MAP_AUTO_REFRESH_SECONDS = 20

# Protected local storage for voluntarily uploaded personal health documents
UPLOADS_DIR = BASE_DIR / "uploads" / "user_documents"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}
MAX_UPLOAD_MB = 5

USER_ROLES = ["patient", "donor", "healthcare_provider", "admin"]

PROVIDER_CATEGORIES = [
    "General Physician",
    "Hospital",
    "Clinic",
    "Blood Bank",
    "Diagnostic Laboratory",
    "Emergency Facility",
    "Specialist Doctor",
]

KNOWLEDGE_CATEGORIES = [
    "Blood Donation",
    "Blood Groups",
    "Blood Components",
    "Donation Preparation",
    "After Donation",
    "General Health Information",
]

DOCUMENT_CATEGORIES = [
    "Blood Test Report",
    "Donation Certificate",
    "Medical Prescription",
    "Doctor Note",
    "Personal Health Record",
    "Other Document",
]

OVERPASS_API_URL = os.environ.get(
    "OVERPASS_API_URL", "https://overpass-api.de/api/interpreter"
).strip()

HEALTH_ASSISTANT_DISCLAIMER = (
    "ASK RAKTASETU provides general, sourced educational information only. "
    "It does NOT diagnose diseases, interpret lab results, prescribe medicines, "
    "or replace consultation with a qualified healthcare professional. "
    "In a medical emergency, seek immediate emergency medical care."
)

DIRECTORY_DISCLAIMER = (
    "Free OpenStreetMap Overpass listings are publicly contributed and unverified. "
    "RAKTASETU never invents doctor names, ratings, consultation availability, "
    "or opening hours. Always verify hours and services directly before visiting."
)
