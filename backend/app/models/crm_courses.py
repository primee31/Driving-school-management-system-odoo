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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Enquiry(Base):
    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(160))
    age: Mapped[Optional[int]] = mapped_column(Integer)
    address: Mapped[Optional[str]] = mapped_column(Text)
    pickup_address: Mapped[Optional[str]] = mapped_column(Text)
    preferred_time_slot: Mapped[Optional[str]] = mapped_column(String(60))
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="call")  # call/walk_in/whatsapp/website
    interested_course_id: Mapped[Optional[int]] = mapped_column(ForeignKey("courses.id"), nullable=True)
    vehicle_preference: Mapped[str] = mapped_column(String(20), default="car")  # car/scooter
    has_existing_ll: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    prefer_woman_instructor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wants_trial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trial_lesson_date: Mapped[Optional[date]] = mapped_column(Date)
    trial_status: Mapped[Optional[str]] = mapped_column(String(24))  # scheduled/completed/no_show
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="new", index=True)
    # new / contacted / trial_scheduled / converted / lost
    notes: Mapped[Optional[str]] = mapped_column(Text)
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date)
    assigned_to_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    converted_learner_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(20), nullable=False)  # car/scooter
    fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_lessons: Mapped[int] = mapped_column(Integer, nullable=False)
    lesson_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    includes_pickup: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    includes_theory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    road_signs_class_included: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    simulator_sessions_included: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    includes_licence_assistance: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    licence_service_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    is_per_lesson: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", foreign_keys="Enrollment.course_id"
    )


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    enrollment_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    preferred_vehicle_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    preferred_instructor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("instructors.id"), nullable=True
    )
    enrolled_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_lessons: Mapped[int] = mapped_column(Integer, nullable=False)
    extra_lessons_purchased: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_lessons: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    late_cancelled_lessons: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    simulator_sessions_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    # active / completed / paused / dropped
    signature_data: Mapped[Optional[str]] = mapped_column(Text)  # Base64 PNG from mobile signature pad
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    review_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_rating: Mapped[Optional[int]] = mapped_column(Integer)
    review_comment: Mapped[Optional[str]] = mapped_column(Text)
    next_course_offered_id: Mapped[Optional[int]] = mapped_column(ForeignKey("courses.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    learner: Mapped["Learner"] = relationship(back_populates="enrollments")
    course: Mapped["Course"] = relationship(back_populates="enrollments", foreign_keys=[course_id])

    @property
    def used_lessons(self) -> int:
        return self.completed_lessons + self.late_cancelled_lessons

    @property
    def total_available_lessons(self) -> int:
        return self.total_lessons + self.extra_lessons_purchased

    @property
    def remaining_lessons(self) -> int:
        return max(0, self.total_available_lessons - self.used_lessons)
