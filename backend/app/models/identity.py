from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(200))

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    password_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    role: Mapped["Role"] = relationship(back_populates="users")
    instructor_profile: Mapped[Optional["Instructor"]] = relationship(
        back_populates="user", uselist=False
    )
    learner_profile: Mapped[Optional["Learner"]] = relationship(
        back_populates="user", uselist=False
    )
    parent_profile: Mapped[Optional["Parent"]] = relationship(
        back_populates="user", uselist=False
    )


class Instructor(Base):
    __tablename__ = "instructors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    gender: Mapped[str] = mapped_column(String(16), nullable=False, default="male")  # male/female/other
    shift_type: Mapped[str] = mapped_column(String(20), nullable=False, default="both")  # morning/evening/both
    specialization: Mapped[str] = mapped_column(String(30), nullable=False, default="both")  # car/scooter/both
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("300.00"))
    license_number: Mapped[Optional[str]] = mapped_column(String(50))
    experience_years: Mapped[int] = mapped_column(Integer, default=3)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joining_date: Mapped[Optional[date]] = mapped_column(Date)

    user: Mapped["User"] = relationship(back_populates="instructor_profile")


class Learner(Base):
    __tablename__ = "learners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), unique=True, nullable=True)
    learner_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(160), index=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    age: Mapped[Optional[int]] = mapped_column(Integer)
    gender: Mapped[Optional[str]] = mapped_column(String(16))
    address: Mapped[Optional[str]] = mapped_column(Text)
    pickup_address: Mapped[Optional[str]] = mapped_column(Text)
    preferred_time_slot: Mapped[Optional[str]] = mapped_column(String(60))
    vehicle_preference: Mapped[str] = mapped_column(String(20), default="car")  # car/scooter/both
    prefer_woman_instructor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_existing_ll: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    existing_ll_number: Mapped[Optional[str]] = mapped_column(String(60))
    has_permanent_dl: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emergency_contact: Mapped[Optional[str]] = mapped_column(String(40))
    converted_from_enquiry_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("enquiries.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    user: Mapped[Optional["User"]] = relationship(back_populates="learner_profile")
    parents: Mapped[list["Parent"]] = relationship(back_populates="learner")
    documents: Mapped[list["Document"]] = relationship(back_populates="learner")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="learner")


class Parent(Base):
    __tablename__ = "parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(30), default="parent")  # father/mother/guardian/spouse
    consent_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_granted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="parent_profile")
    learner: Mapped["Learner"] = relationship(back_populates="parents")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False)  # id_proof/address_proof/photo/ll_copy/form
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100))
    verification_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending/verified/rejected
    verified_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    learner: Mapped["Learner"] = relationship(back_populates="documents")

    __table_args__ = (Index("ix_documents_learner_type", "learner_id", "doc_type"),)
