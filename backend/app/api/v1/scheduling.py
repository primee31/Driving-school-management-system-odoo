from datetime import date, time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    check_parent_consent_for_learner,
    get_current_user,
    get_role_name,
    require_roles,
)
from app.models.crm_courses import Course, Enrollment
from app.models.identity import Instructor, Learner, User
from app.models.licence_fleet import Vehicle
from app.models.scheduling import Lesson, LessonBooking, LessonProgress
from app.services.common import notify_user
from app.services.scheduling import (
    _add_minutes,
    book_lesson,
    cancel_lesson,
    check_operating_hours,
    complete_lesson,
    find_available_resources,
    has_time_conflict,
    send_24h_reminders,
    shift_matches_time,
)

router = APIRouter(tags=["Scheduling & Progress"])


class BookLessonRequest(BaseModel):
    enrollment_id: int
    instructor_id: int
    vehicle_id: int
    scheduled_date: date
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    pickup_required: bool = False
    pickup_address: Optional[str] = None
    prefer_woman_instructor: bool = False
    is_extra: bool = False
    lesson_type: str = "regular"
    notes: Optional[str] = None


class RescheduleRequest(BaseModel):
    scheduled_date: date
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    instructor_id: Optional[int] = None
    vehicle_id: Optional[int] = None


class CancelLessonRequest(BaseModel):
    reason: str = ""


class ReassignInstructorRequest(BaseModel):
    new_instructor_id: int


class ProgressCreate(BaseModel):
    skills_practised: str = "Steering, Braking, Traffic signals"
    steering_score: int = Field(3, ge=1, le=5)
    braking_score: int = Field(3, ge=1, le=5)
    parking_score: int = Field(3, ge=1, le=5)
    reversing_score: int = Field(3, ge=1, le=5)
    hill_start_score: int = Field(3, ge=1, le=5)
    road_awareness_score: int = Field(3, ge=1, le=5)
    comments: Optional[str] = None


def _parse_hhmm(val: str) -> time:
    hh, mm = map(int, val.split(":"))
    if hh < 0 or hh > 23 or mm < 0 or mm > 59:
        raise HTTPException(status_code=400, detail="Invalid time format. Use HH:MM.")
    return time(hh, mm)


@router.get("/scheduling/availability")
def get_availability(
    scheduled_date: date,
    start_time: str = Query(..., pattern=r"^\d{2}:\d{2}$"),
    duration_minutes: int = Query(45, ge=15, le=120),
    vehicle_type: str = Query("car", pattern="^(car|scooter)$"),
    prefer_woman_instructor: bool = False,
    exclude_lesson_id: Optional[int] = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return find_available_resources(
        db=db,
        lesson_date=scheduled_date,
        start_t=_parse_hhmm(start_time),
        duration_minutes=duration_minutes,
        vehicle_type=vehicle_type,
        prefer_woman_instructor=prefer_woman_instructor,
        exclude_lesson_id=exclude_lesson_id,
    )


@router.get("/scheduling/lessons")
def list_lessons(
    scheduled_date: Optional[date] = None,
    status: Optional[str] = None,
    instructor_id: Optional[int] = None,
    learner_id: Optional[int] = None,
    vehicle_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    q = db.query(Lesson)

    if role == "learner" and current_user.learner_profile:
        q = q.filter(Lesson.learner_id == current_user.learner_profile.id)
    elif role == "instructor" and current_user.instructor_profile:
        q = q.filter(Lesson.instructor_id == current_user.instructor_profile.id)
    elif role == "parent":
        if not current_user.parent_profile:
            return []
        check_parent_consent_for_learner(db, current_user, current_user.parent_profile.learner_id)
        q = q.filter(Lesson.learner_id == current_user.parent_profile.learner_id)
    else:
        if instructor_id:
            q = q.filter(Lesson.instructor_id == instructor_id)
        if learner_id:
            q = q.filter(Lesson.learner_id == learner_id)
        if vehicle_id:
            q = q.filter(Lesson.vehicle_id == vehicle_id)

    if scheduled_date:
        q = q.filter(Lesson.scheduled_date == scheduled_date)
    if status:
        q = q.filter(Lesson.status == status)

    rows = q.order_by(Lesson.scheduled_date.desc(), Lesson.start_time.asc()).limit(250).all()
    learners = {l.id: l for l in db.query(Learner).all()}
    instructors = {i.id: i for i in db.query(Instructor).all()}
    vehicles = {v.id: v for v in db.query(Vehicle).all()}
    enrollments = {e.id: e for e in db.query(Enrollment).all()}
    courses = {c.id: c.name for c in db.query(Course).all()}

    out = []
    for l in rows:
        booking = l.booking
        prog = l.progress
        inst = instructors.get(l.instructor_id)
        veh = vehicles.get(l.vehicle_id)
        lrn = learners.get(l.learner_id)
        enr = enrollments.get(l.enrollment_id)
        out.append(
            {
                "id": l.id,
                "enrollment_id": l.enrollment_id,
                "course_name": courses.get(enr.course_id) if enr else "",
                "learner_id": l.learner_id,
                "learner_name": lrn.full_name if lrn else "",
                "instructor_id": l.instructor_id,
                "instructor_name": inst.user.full_name if inst and inst.user else "",
                "instructor_gender": inst.gender if inst else "",
                "vehicle_id": l.vehicle_id,
                "vehicle_code": veh.vehicle_code if veh else "",
                "vehicle_reg": veh.registration_no if veh else "",
                "vehicle_type": veh.vehicle_type if veh else "",
                "lesson_number": l.lesson_number,
                "scheduled_date": str(l.scheduled_date),
                "start_time": l.start_time.strftime("%H:%M"),
                "end_time": l.end_time.strftime("%H:%M"),
                "duration_minutes": l.duration_minutes,
                "lesson_type": l.lesson_type,
                "is_extra": l.is_extra,
                "status": l.status,
                "pickup_required": booking.pickup_required if booking else False,
                "pickup_address": booking.pickup_address if booking else None,
                "prefer_woman_instructor": booking.prefer_woman_instructor if booking else False,
                "late_cancel_deducted": booking.late_cancel_deducted if booking else False,
                "reminder_sent": bool(booking and booking.reminder_sent_at),
                "has_progress": prog is not None,
                "overall_readiness": prog.overall_readiness if prog else None,
            }
        )
    return out


@router.post("/scheduling/lessons", status_code=201)
def create_lesson(
    payload: BookLessonRequest,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    if get_role_name(current_user) == "learner":
        enr = db.query(Enrollment).filter(Enrollment.id == payload.enrollment_id).first()
        if not enr or not current_user.learner_profile or enr.learner_id != current_user.learner_profile.id:
            raise HTTPException(status_code=403, detail="You can only book lessons for your own enrollment.")

    lsn = book_lesson(
        db=db,
        enrollment_id=payload.enrollment_id,
        instructor_id=payload.instructor_id,
        vehicle_id=payload.vehicle_id,
        lesson_date=payload.scheduled_date,
        start_t=_parse_hhmm(payload.start_time),
        booked_by_user_id=current_user.id,
        pickup_required=payload.pickup_required,
        pickup_address=payload.pickup_address,
        prefer_woman_instructor=payload.prefer_woman_instructor,
        is_extra=payload.is_extra,
        lesson_type=payload.lesson_type,
        notes=payload.notes,
    )
    return {
        "id": lsn.id,
        "lesson_number": lsn.lesson_number,
        "scheduled_date": str(lsn.scheduled_date),
        "start_time": lsn.start_time.strftime("%H:%M"),
        "end_time": lsn.end_time.strftime("%H:%M"),
        "status": lsn.status,
    }


@router.patch("/scheduling/lessons/{lesson_id}/reschedule")
def reschedule_lesson(
    lesson_id: int,
    payload: RescheduleRequest,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    if lsn.status != "scheduled":
        raise HTTPException(status_code=400, detail="Only scheduled lessons can be rescheduled.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or lsn.learner_id != current_user.learner_profile.id:
            raise HTTPException(status_code=403, detail="Access denied.")

    new_inst_id = payload.instructor_id or lsn.instructor_id
    new_veh_id = payload.vehicle_id or lsn.vehicle_id
    start_t = _parse_hhmm(payload.start_time)
    end_t = _add_minutes(start_t, lsn.duration_minutes)
    check_operating_hours(db, start_t, end_t)

    inst = db.query(Instructor).filter(Instructor.id == new_inst_id).first()
    if inst and not shift_matches_time(inst.shift_type, start_t, end_t):
        raise HTTPException(status_code=400, detail=f"Instructor works {inst.shift_type} shift only.")

    conflict = has_time_conflict(
        db,
        payload.scheduled_date,
        start_t,
        end_t,
        instructor_id=new_inst_id,
        vehicle_id=new_veh_id,
        learner_id=lsn.learner_id,
        exclude_lesson_id=lsn.id,
    )
    if conflict:
        raise HTTPException(status_code=409, detail=conflict)

    old_when = f"{lsn.scheduled_date} {lsn.start_time.strftime('%H:%M')}"
    lsn.scheduled_date = payload.scheduled_date
    lsn.start_time = start_t
    lsn.end_time = end_t
    lsn.instructor_id = new_inst_id
    lsn.vehicle_id = new_veh_id
    if lsn.booking:
        lsn.booking.rescheduled_count += 1
    learner = db.query(Learner).filter(Learner.id == lsn.learner_id).first()
    if learner and learner.user_id:
        notify_user(
            db, learner.user_id, "reminder", "Lesson Rescheduled",
            f"Lesson #{lsn.lesson_number} moved from {old_when} to {lsn.scheduled_date} {start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}.",
        )
    db.commit()
    return {"id": lsn.id, "scheduled_date": str(lsn.scheduled_date), "start_time": lsn.start_time.strftime("%H:%M")}


@router.post("/scheduling/lessons/{lesson_id}/reassign-instructor")
def reassign_instructor(
    lesson_id: int,
    payload: ReassignInstructorRequest,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    conflict = has_time_conflict(
        db, lsn.scheduled_date, lsn.start_time, lsn.end_time,
        instructor_id=payload.new_instructor_id, exclude_lesson_id=lsn.id,
    )
    if conflict:
        raise HTTPException(status_code=409, detail=conflict)
    new_inst = db.query(Instructor).filter(Instructor.id == payload.new_instructor_id).first()
    if not new_inst:
        raise HTTPException(status_code=404, detail="Instructor not found.")
    lsn.replaced_from_instructor_id = lsn.instructor_id
    lsn.instructor_id = new_inst.id
    learner = db.query(Learner).filter(Learner.id == lsn.learner_id).first()
    if learner and learner.user_id:
        notify_user(
            db, learner.user_id, "leave", "Instructor Updated",
            f"Lesson #{lsn.lesson_number} on {lsn.scheduled_date} ({lsn.start_time.strftime('%H:%M')}) will be taken by {new_inst.user.full_name if new_inst.user else new_inst.employee_code}. Your full progress history has been shared with them.",
        )
    db.commit()
    return {"lesson_id": lsn.id, "new_instructor_id": new_inst.id}


@router.post("/scheduling/lessons/{lesson_id}/cancel")
def cancel_lesson_route(
    lesson_id: int,
    payload: CancelLessonRequest,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or lsn.learner_id != current_user.learner_profile.id:
            raise HTTPException(status_code=403, detail="Access denied.")
    return cancel_lesson(db, lsn, payload.reason)


@router.post("/scheduling/lessons/{lesson_id}/complete")
def complete_lesson_route(
    lesson_id: int,
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    if get_role_name(current_user) == "instructor":
        if not current_user.instructor_profile or lsn.instructor_id != current_user.instructor_profile.id:
            raise HTTPException(status_code=403, detail="You can only complete lessons assigned to you.")
    return complete_lesson(db, lsn)


@router.post("/scheduling/reminders/run")
def trigger_reminders(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    return send_24h_reminders(db)


@router.post("/progress/lessons/{lesson_id}", status_code=201)
def record_lesson_progress(
    lesson_id: int,
    payload: ProgressCreate,
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    if get_role_name(current_user) == "instructor":
        if not current_user.instructor_profile or lsn.instructor_id != current_user.instructor_profile.id:
            raise HTTPException(status_code=403, detail="You can only grade lessons assigned to you.")
    if lsn.status == "scheduled":
        complete_lesson(db, lsn)

    scores = [
        payload.steering_score,
        payload.braking_score,
        payload.parking_score,
        payload.reversing_score,
        payload.hill_start_score,
        payload.road_awareness_score,
    ]
    readiness = round((sum(scores) / (len(scores) * 5)) * 100)

    existing = db.query(LessonProgress).filter(LessonProgress.lesson_id == lesson_id).first()
    if existing:
        existing.skills_practised = payload.skills_practised
        existing.steering_score = payload.steering_score
        existing.braking_score = payload.braking_score
        existing.parking_score = payload.parking_score
        existing.reversing_score = payload.reversing_score
        existing.hill_start_score = payload.hill_start_score
        existing.road_awareness_score = payload.road_awareness_score
        existing.overall_readiness = readiness
        existing.comments = payload.comments
        db.commit()
        return {"id": existing.id, "overall_readiness": readiness, "updated": True}

    inst_id = current_user.instructor_profile.id if current_user.instructor_profile else lsn.instructor_id
    prog = LessonProgress(
        lesson_id=lsn.id,
        learner_id=lsn.learner_id,
        instructor_id=inst_id,
        lesson_number=lsn.lesson_number,
        recorded_date=date.today(),
        skills_practised=payload.skills_practised,
        steering_score=payload.steering_score,
        braking_score=payload.braking_score,
        parking_score=payload.parking_score,
        reversing_score=payload.reversing_score,
        hill_start_score=payload.hill_start_score,
        road_awareness_score=payload.road_awareness_score,
        overall_readiness=readiness,
        comments=payload.comments,
    )
    db.add(prog)
    db.commit()
    db.refresh(prog)
    return {"id": prog.id, "overall_readiness": readiness, "updated": False}


@router.get("/progress/learners/{learner_id}")
def get_learner_progress(
    learner_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    if role == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    elif role == "parent":
        check_parent_consent_for_learner(db, current_user, learner_id)
    elif role == "instructor":
        if not current_user.instructor_profile:
            raise HTTPException(status_code=403, detail="Access denied.")
        assigned = (
            db.query(Lesson)
            .filter(Lesson.learner_id == learner_id, Lesson.instructor_id == current_user.instructor_profile.id)
            .first()
        )
        if not assigned:
            raise HTTPException(status_code=403, detail="You can only view progress for learners assigned to you.")

    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found.")
    enrollment = (
        db.query(Enrollment).filter(Enrollment.learner_id == learner_id).order_by(Enrollment.id.desc()).first()
    )
    instructors = {i.id: (i.user.full_name if i.user else i.employee_code) for i in db.query(Instructor).all()}
    rows = (
        db.query(LessonProgress)
        .filter(LessonProgress.learner_id == learner_id)
        .order_by(LessonProgress.lesson_number.desc())
        .all()
    )
    avg_skills = {
        "steering": round(sum(r.steering_score for r in rows) / len(rows), 1) if rows else 0,
        "braking": round(sum(r.braking_score for r in rows) / len(rows), 1) if rows else 0,
        "parking": round(sum(r.parking_score for r in rows) / len(rows), 1) if rows else 0,
        "reversing": round(sum(r.reversing_score for r in rows) / len(rows), 1) if rows else 0,
        "hill_starts": round(sum(r.hill_start_score for r in rows) / len(rows), 1) if rows else 0,
        "road_awareness": round(sum(r.road_awareness_score for r in rows) / len(rows), 1) if rows else 0,
    }
    avg_readiness = round(sum(r.overall_readiness for r in rows) / len(rows)) if rows else 0
    return {
        "learner_id": learner_id,
        "learner_name": learner.full_name,
        "completed_lessons": enrollment.completed_lessons if enrollment else 0,
        "remaining_lessons": enrollment.remaining_lessons if enrollment else 0,
        "total_lessons": enrollment.total_available_lessons if enrollment else 0,
        "completion_percentage": (
            round((enrollment.used_lessons / enrollment.total_available_lessons) * 100)
            if enrollment and enrollment.total_available_lessons > 0
            else 0
        ),
        "average_readiness": avg_readiness,
        "average_skills": avg_skills,
        "entries": [
            {
                "id": r.id,
                "lesson_id": r.lesson_id,
                "lesson_number": r.lesson_number,
                "recorded_date": str(r.recorded_date),
                "instructor_name": instructors.get(r.instructor_id, "Instructor"),
                "skills_practised": r.skills_practised,
                "steering_score": r.steering_score,
                "braking_score": r.braking_score,
                "parking_score": r.parking_score,
                "reversing_score": r.reversing_score,
                "hill_start_score": r.hill_start_score,
                "road_awareness_score": r.road_awareness_score,
                "overall_readiness": r.overall_readiness,
                "comments": r.comments,
            }
            for r in rows
        ],
    }
