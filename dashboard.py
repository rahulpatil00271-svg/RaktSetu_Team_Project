"""Unified Overview Dashboard page pulling live database metrics for any role."""

import streamlit as st

from modules.authentication import require_auth
from pages.admin_dashboard import render_admin_dashboard
from pages.donor_dashboard import render_donor_dashboard
from pages.find_doctors import render_find_doctors_page
from pages.patient_dashboard import render_patient_dashboard


def render_overview_dashboard() -> None:
    """Route authenticated user cleanly to their role-specific Overview Dashboard."""
    user = require_auth()
    if not user:
        return
    if user.role == "admin":
        render_admin_dashboard()
    elif user.role == "patient":
        render_patient_dashboard(mode="overview")
    elif user.role == "healthcare_provider":
        render_find_doctors_page()
    else:
        render_donor_dashboard()
