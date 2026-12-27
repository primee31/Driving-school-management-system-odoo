from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), nullable=False, index=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id"), nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    lesson_type: Mapped[str] = mapped_column(String(24), default="regular", nullable=False)
    # regular / extra / trial / refresher / simulator
    status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False, index=True)
    # scheduled / completed / cancelled / late_cancelled / no_show
    is_extra: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    replaced_from_vehicle_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehicles.id"), nullable=True
    )
    replaced_from_instructor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("instructors.id"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    booking: Mapped[Optional["LessonBooking"]] = relationship(back_populates="lesson", uselist=False)
    progress: Mapped[Optional["LessonProgress"]] = relationship(back_populates="lesson", uselist=False)

    __table_args__ = (
        Index("ix_lessons_inst_date_time", "instructor_id", "scheduled_date", "start_time", "end_time"),
        Index("ix_lessons_veh_date_time", "vehicle_id", "scheduled_date", "start_time", "end_time"),
    )


class LessonBooking(Base):
    __tablename__ = "lesson_bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), unique=True, nullable=False)
    booked_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    pickup_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pickup_address: Mapped[Optional[str]] = mapped_column(Text)
    prefer_woman_instructor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    booked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    rescheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    cancel_reason: Mapped[Optional[str]] = mapped_column(String(255))
    late_cancel_deducted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    lesson: Mapped["Lesson"] = relationship(back_populates="booking")


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), unique=True, nullable=False)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id"), nullable=False, index=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id"), nullable=False, index=True)
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False)
    skills_practised: Mapped[Optional[str]] = mapped_column(String(300))  # comma-separated tags
    steering_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)  # 1..5
    braking_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    parking_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    reversing_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    hill_start_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    road_awareness_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    overall_readiness: Mapped[int] = mapped_column(Integer, nullable=False, default=60)  # 0..100
    comments: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    lesson: Mapped["Lesson"] = relationship(back_populates="progress")


class InstructorLeave(Base):
    __tablename__ = "instructor_leaves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instructor_id: Mapped[int] = mapped_column(ForeignKey("instructors.id"), nullable=False, index=True)
    leave_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift: Mapped[str] = mapped_column(String(20), default="full_day")  # morning/evening/full_day
    reason: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="reported")  # reported/covered
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
