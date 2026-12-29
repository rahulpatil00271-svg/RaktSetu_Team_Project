"""SQLAlchemy ORM models representing all RAKTASETU database tables."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from database.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Users(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, nullable=False, index=True)
    mobile_number = Column(String(20), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        String(30), nullable=False, default="donor"
    )  # patient, donor, healthcare_provider, admin
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    profile = relationship(
        "UserProfiles", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    availability = relationship(
        "DonorAvailability",
        back_populates="donor",
        uselist=False,
        cascade="all, delete-orphan",
    )
    blood_requests = relationship(
        "BloodRequests",
        back_populates="patient_user",
        cascade="all, delete-orphan",
        foreign_keys="BloodRequests.patient_user_id",
    )
    notifications = relationship(
        "Notifications", back_populates="user", cascade="all, delete-orphan"
    )
    donations = relationship(
        "DonationHistory", back_populates="donor", cascade="all, delete-orphan"
    )
    responses = relationship(
        "RequestResponses", back_populates="donor", cascade="all, delete-orphan"
    )
    documents = relationship(
        "UserDocuments", back_populates="owner", cascade="all, delete-orphan"
    )


class UserProfiles(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    # Priority order: Age, Gender, Blood Group, Location
    age = Column(Integer, nullable=False)
    gender = Column(String(40), nullable=False)
    blood_group = Column(String(5), nullable=False, index=True)
    location_label = Column(String(160), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_consent = Column(Boolean, nullable=False, default=False)
    donor_discovery_enabled = Column(Boolean, nullable=False, default=True)
    notify_in_app = Column(Boolean, nullable=False, default=True)
    notify_email_future = Column(Boolean, nullable=False, default=False)
    notify_sms_future = Column(Boolean, nullable=False, default=False)
    notify_browser_future = Column(Boolean, nullable=False, default=False)
    consent_contact_sharing = Column(Boolean, nullable=False, default=False)
    is_verified_donor = Column(Boolean, nullable=False, default=False)
    completed_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user = relationship("Users", back_populates="profile")


class Hospitals(Base):
    __tablename__ = "hospitals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False, index=True)
    facility_type = Column(String(30), nullable=False, default="Hospital")  # Hospital | Blood Bank
    city = Column(String(100), nullable=False, index=True)
    address_area = Column(String(220), nullable=False)
    contact_number = Column(String(30), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    is_verified = Column(Boolean, nullable=False, default=False)
    verified_by_admin_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_by_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    registration_notes = Column(Text, nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    blood_requests = relationship("BloodRequests", back_populates="hospital")


class BloodRequests(Base):
    __tablename__ = "blood_requests"

    id = Column(Integer, primary_key=True, index=True)
    patient_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hospital_id = Column(
        Integer, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True
    )
    required_blood_group = Column(String(5), nullable=False, index=True)
    units_required = Column(Integer, nullable=False, default=1)
    patient_name = Column(String(120), nullable=False)
    hospital_name = Column(String(160), nullable=False)
    hospital_location = Column(String(220), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    emergency_priority = Column(String(20), nullable=False, default="High")
    required_date = Column(Date, nullable=False)
    additional_info = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="Pending", index=True)
    is_flagged_suspicious = Column(Boolean, nullable=False, default=False)
    is_verified_by_admin = Column(Boolean, nullable=False, default=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    contact_sharing_consent = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    patient_user = relationship(
        "Users", back_populates="blood_requests", foreign_keys=[patient_user_id]
    )
    hospital = relationship("Hospitals", back_populates="blood_requests")
    responses = relationship(
        "RequestResponses", back_populates="blood_request", cascade="all, delete-orphan"
    )
    notifications = relationship(
        "Notifications", back_populates="blood_request", cascade="all, delete-orphan"
    )
    reports = relationship(
        "Reports", back_populates="blood_request", cascade="all, delete-orphan"
    )


class DonorAvailability(Base):
    __tablename__ = "donor_availability"

    id = Column(Integer, primary_key=True, index=True)
    donor_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    status = Column(String(40), nullable=False, default="Available")
    max_distance_km = Column(Integer, nullable=False, default=25)
    notes = Column(String(240), nullable=True)
    last_seen_at = Column(DateTime(timezone=True), default=_utcnow, nullable=True)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    donor = relationship("Users", back_populates="availability")


class RequestResponses(Base):
    __tablename__ = "request_responses"
    __table_args__ = (
        UniqueConstraint("request_id", "donor_user_id", name="uq_request_donor"),
    )

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(
        Integer,
        ForeignKey("blood_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    donor_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    response_status = Column(String(20), nullable=False)  # Accepted, Declined
    donor_message = Column(String(300), nullable=True)
    consent_share_contact = Column(Boolean, nullable=False, default=False)
    approximate_distance_km = Column(Float, nullable=True)
    responded_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    blood_request = relationship("BloodRequests", back_populates="responses")
    donor = relationship("Users", back_populates="responses")


class Notifications(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_id = Column(
        Integer, ForeignKey("blood_requests.id", ondelete="CASCADE"), nullable=True
    )
    category = Column(String(40), nullable=False, default="match_alert")
    # match_alert, request_update, response_update, verification
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    required_blood_group = Column(String(5), nullable=True)
    approximate_location = Column(String(160), nullable=True)
    emergency_priority = Column(String(20), nullable=True)
    required_date_str = Column(String(20), nullable=True)
    is_read = Column(Boolean, nullable=False, default=False)
    delivery_channel = Column(String(20), nullable=False, default="in_app")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user = relationship("Users", back_populates="notifications")
    blood_request = relationship("BloodRequests", back_populates="notifications")


class DonationHistory(Base):
    __tablename__ = "donation_history"

    id = Column(Integer, primary_key=True, index=True)
    donor_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    donation_date = Column(Date, nullable=False)
    donation_location = Column(String(180), nullable=False)
    donation_status = Column(String(40), nullable=False, default="Self-reported")
    notes = Column(String(280), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    donor = relationship("Users", back_populates="donations")


class Reports(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(
        Integer,
        ForeignKey("blood_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reporter_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="Open")
    admin_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    blood_request = relationship("BloodRequests", back_populates="reports")


class HealthcareProviders(Base):
    __tablename__ = "healthcare_providers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(180), nullable=False, index=True)
    category = Column(String(60), nullable=False, index=True)
    # General Physician | Hospital | Clinic | Blood Bank | Diagnostic Laboratory | Emergency Facility | Specialist Doctor
    address = Column(String(260), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    phone = Column(String(40), nullable=True)
    website = Column(String(240), nullable=True)
    source = Column(String(60), nullable=False, default="Directory Submission")
    is_verified = Column(Boolean, nullable=False, default=False)
    verified_by_admin_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_by_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes = Column(Text, nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class MedicalKnowledge(Base):
    __tablename__ = "medical_knowledge"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(180), nullable=False, index=True)
    category = Column(String(60), nullable=False, index=True)
    question = Column(String(260), nullable=False)
    answer = Column(Text, nullable=False)
    source_name = Column(String(160), nullable=False)
    source_url = Column(String(300), nullable=True)
    published_date = Column(String(30), nullable=False)
    keywords = Column(String(400), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class UserDocuments(Base):
    __tablename__ = "user_documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename = Column(String(220), nullable=False)
    stored_filename = Column(String(160), unique=True, nullable=False)
    mime_type = Column(String(80), nullable=False, default="application/octet-stream")
    file_size_bytes = Column(Integer, nullable=False, default=0)
    category = Column(String(60), nullable=False, default="Personal Health Record")
    notes = Column(String(300), nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    owner = relationship("Users", back_populates="documents")
