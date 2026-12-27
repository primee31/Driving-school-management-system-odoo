from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.crm_courses import Course, Enrollment
from app.models.finance_platform import Invoice
from app.models.identity import Instructor, Learner
from app.models.licence_fleet import Vehicle
from app.models.scheduling import InstructorLeave, Lesson, LessonBooking
from app.services.billing import calculate_invoice_totals, next_invoice_number
from app.services.common import get_setting_decimal, get_setting_int, notify_roles, notify_user


def _to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def _add_minutes(t: time, minutes: int) -> time:
    total = _to_minutes(t) + minutes
    if total >= 24 * 60:
        raise HTTPException(status_code=400, detail="Lesson end time exceeds midnight.")
    return time(hour=total // 60, minute=total % 60)


def shift_matches_time(shift_type: str, start_t: time, end_t: time) -> bool:
    """Morning shift: 06:00-14:00, Evening shift: 12:00-20:00, Both: 06:00-20:00."""
    if shift_type == "both":
        return True
    s = _to_minutes(start_t)
    e = _to_minutes(end_t)
    if shift_type == "morning":
        return s >= 6 * 60 and e <= 14 * 60
    if shift_type == "evening":
        return s >= 12 * 60 and e <= 20 * 60
    return True


def check_operating_hours(db: Session, start_t: time, end_t: time) -> None:
    open_h = get_setting_int(db, "school_open_hour", 6)
    close_h = get_setting_int(db, "school_close_hour", 20)
    if _to_minutes(start_t) < open_h * 60 or _to_minutes(end_t) > close_h * 60:
        raise HTTPException(
            status_code=400,
            detail=f"Lessons must be within operating hours ({open_h:02d}:00 to {close_h:02d}:00).",
        )


def check_instructor_on_leave(db: Session, instructor_id: int, lesson_date: date, start_t: time) -> bool:
    shift_needed = "morning" if start_t.hour < 13 else "evening"
    leave = (
        db.query(InstructorLeave)
        .filter(
            InstructorLeave.instructor_id == instructor_id,
            InstructorLeave.leave_date == lesson_date,
            InstructorLeave.shift.in_(["full_day", shift_needed]),
        )
        .first()
    )
    return leave is not None


def has_time_conflict(
    db: Session,
    lesson_date: date,
    start_t: time,
    end_t: time,
    instructor_id: Optional[int] = None,
    vehicle_id: Optional[int] = None,
    learner_id: Optional[int] = None,
    exclude_lesson_id: Optional[int] = None,
) -> Optional[str]:
    base_filters = [
        Lesson.scheduled_date == lesson_date,
        Lesson.status == "scheduled",
        Lesson.start_time < end_t,
        Lesson.end_time > start_t,
    ]
    if exclude_lesson_id:
        base_filters.append(Lesson.id != exclude_lesson_id)

    if learner_id is not None:
        conflict = db.query(Lesson).filter(and_(*base_filters, Lesson.learner_id == learner_id)).first()
        if conflict:
            return f"Learner already has a scheduled lesson ({conflict.start_time.strftime('%H:%M')}–{conflict.end_time.strftime('%H:%M')}) on {lesson_date}."

    if instructor_id is not None:
        conflict = db.query(Lesson).filter(and_(*base_filters, Lesson.instructor_id == instructor_id)).first()
        if conflict:
            return f"Instructor already has a scheduled lesson ({conflict.start_time.strftime('%H:%M')}–{conflict.end_time.strftime('%H:%M')}) on {lesson_date}."

    if vehicle_id is not None:
        conflict = db.query(Lesson).filter(and_(*base_filters, Lesson.vehicle_id == vehicle_id)).first()
        if conflict:
            return f"Vehicle is already booked ({conflict.start_time.strftime('%H:%M')}–{conflict.end_time.strftime('%H:%M')}) on {lesson_date}."

    return None


def find_available_resources(
    db: Session,
    lesson_date: date,
    start_t: time,
    duration_minutes: int,
    vehicle_type: str,
    prefer_woman_instructor: bool = False,
    exclude_lesson_id: Optional[int] = None,
) -> dict:
    end_t = _add_minutes(start_t, duration_minutes)
    check_operating_hours(db, start_t, end_t)

    inst_q = db.query(Instructor).filter(
        Instructor.is_available == True,
        Instructor.specialization.in_([vehicle_type, "both"]),
    )
    if prefer_woman_instructor:
        inst_q = inst_q.filter(Instructor.gender == "female")

    free_instructors = []
    for inst in inst_q.all():
        if not shift_matches_time(inst.shift_type, start_t, end_t):
            continue
        if check_instructor_on_leave(db, inst.id, lesson_date, start_t):
            continue
        if has_time_conflict(db, lesson_date, start_t, end_t, instructor_id=inst.id, exclude_lesson_id=exclude_lesson_id):
            continue
        free_instructors.append(
            {
                "id": inst.id,
                "name": inst.user.full_name if inst.user else inst.employee_code,
                "employee_code": inst.employee_code,
                "gender": inst.gender,
                "shift_type": inst.shift_type,
                "specialization": inst.specialization,
            }
        )

    veh_q = db.query(Vehicle).filter(
        Vehicle.vehicle_type == vehicle_type,
        Vehicle.status.in_(["available", "in_use"]),
    )
    free_vehicles = []
    for v in veh_q.all():
        if has_time_conflict(db, lesson_date, start_t, end_t, vehicle_id=v.id, exclude_lesson_id=exclude_lesson_id):
            continue
        free_vehicles.append(
            {
                "id": v.id,
                "vehicle_code": v.vehicle_code,
                "registration_no": v.registration_no,
                "make_model": v.make_model,
                "vehicle_type": v.vehicle_type,
                "dual_control": v.dual_control,
            }
        )

    return {
        "date": str(lesson_date),
        "start_time": start_t.strftime("%H:%M"),
        "end_time": end_t.strftime("%H:%M"),
        "duration_minutes": duration_minutes,
        "instructors": free_instructors,
        "vehicles": free_vehicles,
    }


def book_lesson(
    db: Session,
    enrollment_id: int,
    instructor_id: int,
    vehicle_id: int,
    lesson_date: date,
    start_t: time,
    booked_by_user_id: Optional[int],
    pickup_required: bool = False,
    pickup_address: Optional[str] = None,
    prefer_woman_instructor: bool = False,
    is_extra: bool = False,
    lesson_type: str = "regular",
    notes: Optional[str] = None,
) -> Lesson:
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    course = db.query(Course).filter(Course.id == enrollment.course_id).first()
    learner = db.query(Learner).filter(Learner.id == enrollment.learner_id).first()
    instructor = db.query(Instructor).filter(Instructor.id == instructor_id).first()
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()

    if not instructor or not instructor.is_available:
        raise HTTPException(status_code=400, detail="Selected instructor is unavailable.")
    if not vehicle or vehicle.status in ("breakdown", "maintenance"):
        raise HTTPException(status_code=400, detail="Selected vehicle is unavailable for booking.")

    if prefer_woman_instructor and instructor.gender != "female":
        raise HTTPException(status_code=400, detail="Please select a woman instructor matching the request.")

    if vehicle.vehicle_type != course.vehicle_type and lesson_type != "trial":
        raise HTTPException(
            status_code=400,
            detail=f"Course requires a {course.vehicle_type}, not a {vehicle.vehicle_type}.",
        )

    if start_t.minute % 15 != 0:
        raise HTTPException(status_code=400, detail="Start time must be on a 15-minute interval (e.g., 07:00, 07:15, 07:30, 07:45).")

    duration = course.lesson_duration_minutes
    end_t = _add_minutes(start_t, duration)
    check_operating_hours(db, start_t, end_t)

    if not shift_matches_time(instructor.shift_type, start_t, end_t):
        raise HTTPException(
            status_code=400,
            detail=f"Instructor works the {instructor.shift_type} shift and is unavailable at {start_t.strftime('%H:%M')}.",
        )
    if check_instructor_on_leave(db, instructor_id, lesson_date, start_t):
        raise HTTPException(status_code=400, detail="Instructor is on leave for this date and shift.")

    # Auto-detect balance overflow => require extra flag or warn clearly
    scheduled_count = (
        db.query(Lesson)
        .filter(Lesson.enrollment_id == enrollment_id, Lesson.status == "scheduled")
        .count()
    )
    if not is_extra and lesson_type != "trial":
        if enrollment.remaining_lessons <= scheduled_count:
            raise HTTPException(
                status_code=400,
                detail="Course lesson balance is exhausted. Mark this booking as an Extra Lesson (charged at the configured extra lesson rate).",
            )

    conflict = has_time_conflict(
        db, lesson_date, start_t, end_t,
        instructor_id=instructor_id, vehicle_id=vehicle_id, learner_id=learner.id
    )
    if conflict:
        raise HTTPException(status_code=409, detail=conflict)

    # Compute sequential lesson number
    next_num = enrollment.used_lessons + scheduled_count + 1

    lesson = Lesson(
        enrollment_id=enrollment_id,
        learner_id=learner.id,
        instructor_id=instructor_id,
        vehicle_id=vehicle_id,
        lesson_number=next_num,
        scheduled_date=lesson_date,
        start_time=start_t,
        end_time=end_t,
        duration_minutes=duration,
        lesson_type="extra" if is_extra else ("refresher" if course.is_per_lesson else lesson_type),
        status="scheduled",
        is_extra=is_extra,
        notes=notes,
    )
    db.add(lesson)
    db.flush()

    booking = LessonBooking(
        lesson_id=lesson.id,
        booked_by_user_id=booked_by_user_id,
        pickup_required=pickup_required,
        pickup_address=pickup_address or learner.pickup_address,
        prefer_woman_instructor=prefer_woman_instructor,
    )
    db.add(booking)

    # Keep preferred vehicle updated if learner doesn't have one yet
    if not enrollment.preferred_vehicle_id and course.vehicle_type == vehicle.vehicle_type:
        enrollment.preferred_vehicle_id = vehicle.id

    if is_extra:
        enrollment.extra_lessons_purchased += 1
        extra_rate = get_setting_decimal(db, "extra_lesson_fee", "450")
        totals = calculate_invoice_totals(
            db=db,
            course_fee=Decimal("0.00"),
            extra_lesson_fee=extra_rate,
            licence_service_fee=Decimal("0.00"),
            govt_fee_amount=Decimal("0.00"),
        )
        db.add(
            Invoice(
                invoice_number=next_invoice_number(db),
                learner_id=learner.id,
                enrollment_id=enrollment.id,
                issue_date=date.today(),
                due_date=date.today() + timedelta(days=7),
                extra_lesson_fee=extra_rate,
                taxable_amount=totals["taxable_amount"],
                gst_applicable=totals["gst_applicable"],
                gst_rate=totals["gst_rate"],
                gst_amount=totals["gst_amount"],
                govt_fee_amount=Decimal("0.00"),
                total_amount=totals["total_amount"],
                paid_amount=Decimal("0.00"),
                status="unpaid",
                notes=f"Auto-billed extra lesson #{lesson.lesson_number} on {lesson_date} @ ₹{extra_rate}",
            )
        )

    # Notify learner and instructor
    notify_user(
        db,
        learner.user_id,
        "reminder",
        "Lesson Confirmed",
        f"Lesson #{lesson.lesson_number} booked for {lesson_date} at {start_t.strftime('%H:%M')} with {instructor.user.full_name if instructor.user else 'Instructor'} ({vehicle.vehicle_code}).",
    )
    notify_user(
        db,
        instructor.user_id,
        "general",
        "New Lesson Assigned",
        f"You are assigned to {learner.full_name} on {lesson_date} at {start_t.strftime('%H:%M')} ({vehicle.vehicle_code}).",
    )

    db.commit()
    db.refresh(lesson)
    return lesson


def cancel_lesson(db: Session, lesson: Lesson, reason: str = "") -> dict:
    if lesson.status != "scheduled":
        raise HTTPException(status_code=400, detail="Only scheduled lessons can be cancelled.")

    cutoff_hours = get_setting_int(db, "late_cancel_hours", 3)
    lesson_start_dt = datetime.combine(lesson.scheduled_date, lesson.start_time)
    now_dt = datetime.now()
    hours_until = (lesson_start_dt - now_dt).total_seconds() / 3600.0
    if hours_until <= 0:
        raise HTTPException(
            status_code=400,
            detail="Cancellation after a lesson has already started is not allowed.",
        )
    is_late = hours_until < cutoff_hours

    booking = db.query(LessonBooking).filter(LessonBooking.lesson_id == lesson.id).first()
    enrollment = db.query(Enrollment).filter(Enrollment.id == lesson.enrollment_id).first()
    learner = db.query(Learner).filter(Learner.id == lesson.learner_id).first()

    if is_late:
        lesson.status = "late_cancelled"
        if booking:
            booking.late_cancel_deducted = True
        if enrollment:
            enrollment.late_cancelled_lessons += 1
    else:
        lesson.status = "cancelled"

    if booking:
        booking.cancelled_at = now_dt
        booking.cancel_reason = reason

    if learner and learner.user_id:
        msg = (
            f"Lesson #{lesson.lesson_number} on {lesson.scheduled_date} was cancelled within {cutoff_hours}h and counts as 1 used lesson."
            if is_late
            else f"Lesson #{lesson.lesson_number} on {lesson.scheduled_date} was cancelled with no lesson deduction."
        )
        notify_user(db, learner.user_id, "general", "Lesson Cancelled", msg)

    db.commit()
    return {
        "lesson_id": lesson.id,
        "status": lesson.status,
        "late_cancel_deducted": is_late,
        "cutoff_hours": cutoff_hours,
        "remaining_lessons": enrollment.remaining_lessons if enrollment else 0,
    }


def complete_lesson(db: Session, lesson: Lesson) -> dict:
    if lesson.status != "scheduled":
        raise HTTPException(status_code=400, detail="Only scheduled lessons can be marked completed.")

    lesson.status = "completed"
    enrollment = db.query(Enrollment).filter(Enrollment.id == lesson.enrollment_id).first()
    if enrollment:
        enrollment.completed_lessons += 1
        if enrollment.remaining_lessons == 0:
            enrollment.status = "completed"
    db.commit()
    return {
        "lesson_id": lesson.id,
        "status": "completed",
        "completed_lessons": enrollment.completed_lessons if enrollment else 0,
        "remaining_lessons": enrollment.remaining_lessons if enrollment else 0,
    }


def send_24h_reminders(db: Session) -> dict:
    lead_hours = get_setting_int(db, "reminder_hours_before", 24)
    now = datetime.now()
    horizon = now + timedelta(hours=lead_hours)
    today = now.date()
    tomorrow = horizon.date()

    lessons = (
        db.query(Lesson)
        .filter(
            Lesson.status == "scheduled",
            Lesson.scheduled_date.in_([today, tomorrow]),
        )
        .all()
    )
    sent_count = 0
    for lsn in lessons:
        start_dt = datetime.combine(lsn.scheduled_date, lsn.start_time)
        if not (now <= start_dt <= horizon):
            continue
        booking = db.query(LessonBooking).filter(LessonBooking.lesson_id == lsn.id).first()
        if booking and booking.reminder_sent_at:
            continue
        learner = db.query(Learner).filter(Learner.id == lsn.learner_id).first()
        vehicle = db.query(Vehicle).filter(Vehicle.id == lsn.vehicle_id).first()
        if learner and learner.user_id:
            notify_user(
                db,
                learner.user_id,
                "reminder",
                "Upcoming Lesson Reminder",
                f"Reminder: Lesson #{lsn.lesson_number} is scheduled on {lsn.scheduled_date} at {lsn.start_time.strftime('%H:%M')} in {vehicle.vehicle_code if vehicle else 'school vehicle'}. Remember: cancelling <3h before counts as a used lesson.",
            )
        if booking:
            booking.reminder_sent_at = now
        sent_count += 1
    db.commit()
    return {"reminders_sent": sent_count, "lead_hours": lead_hours}
