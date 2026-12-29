"""Authentication, registration, role guards, and session management."""

from typing import Optional, Tuple

import streamlit as st
from sqlalchemy import or_

from database.db import get_db
from database.models import DonorAvailability, Users
from utils.security import hash_password, verify_password
from utils.validators import (
    normalize_email,
    normalize_mobile,
    validate_email,
    validate_full_name,
    validate_mobile,
    validate_password,
)


def init_session_state() -> None:
    """Initialize Streamlit session keys without overwriting existing state."""
    defaults = {
        "auth_user_id": None,
        "auth_user_name": None,
        "auth_user_email": None,
        "auth_user_role": None,
        "current_page": "landing",
        "auth_tab": "login",
        "pending_intent_role": "donor",
        "selected_request_id": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def is_authenticated() -> bool:
    return bool(st.session_state.get("auth_user_id"))


def get_current_user() -> Optional[Users]:
    """Fetch the currently authenticated active user from SQLite."""
    user_id = st.session_state.get("auth_user_id")
    if not user_id:
        return None
    with get_db() as db:
        user = db.query(Users).filter(Users.id == user_id, Users.is_active.is_(True)).first()
        if not user:
            logout_user()
            return None
        return user


def has_admin_account() -> bool:
    """Return True if at least one active admin user exists in the database."""
    with get_db() as db:
        return (
            db.query(Users.id)
            .filter(Users.role == "admin", Users.is_active.is_(True))
            .first()
            is not None
        )


def register_user(
    full_name: str,
    email: str,
    mobile_number: str,
    password: str,
    confirm_password: str,
    role: str = "donor",
) -> Tuple[bool, str, Optional[Users]]:
    """Validate and register a new user account with salted password hashing."""
    if role not in {"patient", "donor", "healthcare_provider"}:
        return False, "Invalid account type selected.", None

    ok, msg = validate_full_name(full_name)
    if not ok:
        return False, msg, None
    ok, msg = validate_email(email)
    if not ok:
        return False, msg, None
    ok, msg = validate_mobile(mobile_number)
    if not ok:
        return False, msg, None
    ok, msg = validate_password(password, confirm_password)
    if not ok:
        return False, msg, None

    clean_email = normalize_email(email)
    clean_mobile = normalize_mobile(mobile_number)
    clean_name = full_name.strip()

    with get_db() as db:
        existing = (
            db.query(Users)
            .filter(or_(Users.email == clean_email, Users.mobile_number == clean_mobile))
            .first()
        )
        if existing:
            if existing.email == clean_email:
                return False, "An account with this email address already exists.", None
            return False, "An account with this mobile number already exists.", None

        user = Users(
            full_name=clean_name,
            email=clean_email,
            mobile_number=clean_mobile,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.flush()

        if role == "donor":
            availability = DonorAvailability(
                donor_user_id=user.id,
                status="Available",
                max_distance_km=25,
            )
            db.add(availability)

        db.flush()
        db.refresh(user)

    return True, "Account created. Please complete your profile next.", user


def bootstrap_first_admin(
    full_name: str,
    email: str,
    mobile_number: str,
    password: str,
    confirm_password: str,
) -> Tuple[bool, str, Optional[Users]]:
    """One-time admin creation when no admin exists yet (prevents hardcoded creds)."""
    if has_admin_account():
        return False, "An administrator account is already configured.", None

    ok, msg = validate_full_name(full_name)
    if not ok:
        return False, msg, None
    ok, msg = validate_email(email)
    if not ok:
        return False, msg, None
    ok, msg = validate_mobile(mobile_number)
    if not ok:
        return False, msg, None
    ok, msg = validate_password(password, confirm_password)
    if not ok:
        return False, msg, None

    clean_email = normalize_email(email)
    clean_mobile = normalize_mobile(mobile_number)

    with get_db() as db:
        if (
            db.query(Users)
            .filter(or_(Users.email == clean_email, Users.mobile_number == clean_mobile))
            .first()
        ):
            return False, "Email or mobile number is already registered.", None

        admin_user = Users(
            full_name=full_name.strip(),
            email=clean_email,
            mobile_number=clean_mobile,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        db.add(admin_user)
        db.flush()
        db.refresh(admin_user)

    return True, "Administrator account created successfully.", admin_user


def authenticate_user(email: str, password: str) -> Tuple[bool, str, Optional[Users]]:
    """Authenticate an account by email and password."""
    clean_email = normalize_email(email)
    if not clean_email or not password:
        return False, "Please enter both email and password.", None

    with get_db() as db:
        user = db.query(Users).filter(Users.email == clean_email).first()
        if not user or not verify_password(password, user.password_hash):
            return False, "Invalid email address or password.", None
        if not user.is_active:
            return (
                False,
                "This account has been deactivated by an administrator.",
                None,
            )
        return True, "Signed in successfully.", user


def start_user_session(user: Users, destination: Optional[str] = None) -> None:
    """Populate Streamlit session state for the signed-in user."""
    st.session_state["auth_user_id"] = user.id
    st.session_state["auth_user_name"] = user.full_name
    st.session_state["auth_user_email"] = user.email
    st.session_state["auth_user_role"] = user.role
    if destination:
        st.session_state["current_page"] = destination


def logout_user() -> None:
    """Clear authentication state and return to the landing page."""
    st.session_state["auth_user_id"] = None
    st.session_state["auth_user_name"] = None
    st.session_state["auth_user_email"] = None
    st.session_state["auth_user_role"] = None
    st.session_state["selected_request_id"] = None
    st.session_state["current_page"] = "landing"


def require_auth(allowed_roles: Optional[set] = None) -> Optional[Users]:
    """Protect dashboard pages from unauthenticated or unauthorized access."""
    user = get_current_user()
    if not user:
        st.warning("Please log in to access this page.")
        st.session_state["current_page"] = "auth"
        st.rerun()
        return None
    if allowed_roles and user.role not in allowed_roles:
        st.error("You do not have permission to view this dashboard.")
        if user.role == "admin":
            st.session_state["current_page"] = "admin_dashboard"
        elif user.role == "patient":
            st.session_state["current_page"] = "patient_dashboard"
        elif user.role == "healthcare_provider":
            st.session_state["current_page"] = "find_doctors"
        else:
            st.session_state["current_page"] = "donor_dashboard"
        return None
    return user
