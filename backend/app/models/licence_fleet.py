from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # CAR-01, SCT-01
    registration_no: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # car/scooter
    make_model: Mapped[str] = mapped_column(String(80), nullable=False)
    year: Mapped[int] = mapped_column(Integer, default=2023)
    dual_control: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(20), default="petrol")
    odometer_km: Mapped[int] = mapped_column(Integer, default=0)
    insurance_expiry: Mapped[Optional[date]] = mapped_column(Date, index=True)
    puc_expiry: Mapped[Optional[date]] = mapped_column(Date, index=True)
    fitness_expiry: Mapped[Optional[date]] = mapped_column(Date, index=True)
    last_service_date: Mapped[Optional[date]] = mapped_column(Date)
    next_service_due: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="available", nullable=False, index=True)
    # available / in_use / maintenance / breakdown
    breakdown_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assigned_instructor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("instructors.id"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text)


class VehicleMaintenance(Base):
    __tablename__ = "vehicle_maintenance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    record_type: Mapped[str] = mapped_column(String(30), nullable=False)  # service/repair/breakdown/inspection
    description: Mapped[str] = mapped_column(Text, nullable=False)
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    odometer_km: Mapped[Optional[int]] = mapped_column(Integer)
    vendor: Mapped[Optional[str]] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="completed")  # open/in_progress/completed
    reported_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class FuelExpense(Base):
    __tablename__ = "fuel_expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    fill_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    liters: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    odometer_km: Mapped[Optional[int]] = mapped_column(Integer)
    station: Mapped[Optional[str]] = mapped_column(String(120))
    recorded_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class TrafficFine(Base):
    __tablename__ = "traffic_fines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    instructor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("instructors.id"), nullable=True, index=True)
    lesson_id: Mapped[Optional[int]] = mapped_column(ForeignKey("lessons.id"), nullable=True)
    violation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    violation_time: Mapped[Optional[datetime]] = mapped_column(DateTime)
    incident_clock: Mapped[Optional[str]] = mapped_column(String(8))  # HH:MM for tracing
    violation_type: Mapped[str] = mapped_column(String(120), nullable=False)
    challan_number: Mapped[Optional[str]] = mapped_column(String(60))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="unpaid")  # unpaid/paid/disputed
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class LicenceRecord(Base):
    __tablename__ = "licence_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    enrollment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("enrollments.id"), nullable=True)
    stage: Mapped[str] = mapped_column(String(32), default="docs_collected", nullable=False, index=True)
    # docs_collected / ll_applied / ll_issued / eligible_for_test / test_booked / retest_needed / dl_obtained
    doc_verification_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    # pending / verified / rejected
    ll_application_no: Mapped[Optional[str]] = mapped_column(String(60))
    ll_number: Mapped[Optional[str]] = mapped_column(String(60))
    ll_issue_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    ll_expiry_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    dl_number: Mapped[Optional[str]] = mapped_column(String(60))
    dl_obtained_date: Mapped[Optional[date]] = mapped_column(Date)
    rto_office: Mapped[str] = mapped_column(String(80), default="MH-12 Pune RTO")
    notes: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class RTOTest(Base):
    __tablename__ = "rto_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    licence_record_id: Mapped[int] = mapped_column(
        ForeignKey("licence_records.id"), nullable=False, index=True
    )
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    test_slot: Mapped[Optional[str]] = mapped_column(String(30))
    assigned_vehicle_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    used_preferred_vehicle: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    result: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    # pending / passed / failed / absent
    extra_lessons_recommended: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    examiner_notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
