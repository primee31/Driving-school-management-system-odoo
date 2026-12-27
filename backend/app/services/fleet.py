from datetime import date, time
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.identity import Instructor, Learner
from app.models.licence_fleet import TrafficFine, Vehicle, VehicleMaintenance
from app.models.scheduling import Lesson
from app.services.common import notify_roles, notify_user
from app.services.scheduling import has_time_conflict


def report_vehicle_breakdown(
    db: Session,
    vehicle: Vehicle,
    description: str,
    reported_by_id: Optional[int],
    estimated_cost: float = 0.0,
) -> dict:
    vehicle.status = "breakdown"
    vehicle.breakdown_count = (vehicle.breakdown_count or 0) + 1

    maint = VehicleMaintenance(
        vehicle_id=vehicle.id,
        record_type="breakdown",
        description=description,
        service_date=date.today(),
        cost=Decimal(str(estimated_cost)),
        odometer_km=vehicle.odometer_km,
        status="open",
        reported_by_id=reported_by_id,
    )
    db.add(maint)

    today = date.today()
    affected_lessons = (
        db.query(Lesson)
        .filter(
            Lesson.vehicle_id == vehicle.id,
            Lesson.status == "scheduled",
            Lesson.scheduled_date >= today,
        )
        .order_by(Lesson.scheduled_date, Lesson.start_time)
        .all()
    )

    notify_roles(
        db,
        ["admin", "staff"],
        "breakdown",
        f"URGENT Breakdown: {vehicle.vehicle_code}",
        f"{vehicle.vehicle_code} ({vehicle.registration_no}) reported broken down: {description}. {len(affected_lessons)} upcoming lesson(s) need reassignment.",
    )

    db.commit()
    db.refresh(maint)

    # Return affected lessons + candidate replacement vehicles
    affected_list = []
    for lsn in affected_lessons:
        learner = db.query(Learner).filter(Learner.id == lsn.learner_id).first()
        candidates = (
            db.query(Vehicle)
            .filter(
                Vehicle.vehicle_type == vehicle.vehicle_type,
                Vehicle.status.in_(["available", "in_use"]),
                Vehicle.id != vehicle.id,
            )
            .all()
        )
        free_candidates = [
            {
                "id": c.id,
                "vehicle_code": c.vehicle_code,
                "registration_no": c.registration_no,
                "make_model": c.make_model,
            }
            for c in candidates
            if not has_time_conflict(db, lsn.scheduled_date, lsn.start_time, lsn.end_time, vehicle_id=c.id)
        ]
        affected_list.append(
            {
                "lesson_id": lsn.id,
                "learner_name": learner.full_name if learner else "Unknown",
                "scheduled_date": str(lsn.scheduled_date),
                "start_time": lsn.start_time.strftime("%H:%M"),
                "end_time": lsn.end_time.strftime("%H:%M"),
                "available_replacements": free_candidates,
            }
        )

    return {
        "vehicle_id": vehicle.id,
        "vehicle_code": vehicle.vehicle_code,
        "status": vehicle.status,
        "breakdown_count": vehicle.breakdown_count,
        "maintenance_record_id": maint.id,
        "affected_lessons": affected_list,
    }


def reassign_lesson_vehicle(db: Session, lesson: Lesson, new_vehicle_id: int) -> dict:
    old_veh = db.query(Vehicle).filter(Vehicle.id == lesson.vehicle_id).first()
    new_veh = db.query(Vehicle).filter(Vehicle.id == new_vehicle_id).first()
    if not new_veh or new_veh.status in ("breakdown", "maintenance"):
        raise HTTPException(status_code=400, detail="Replacement vehicle is unavailable.")
    if old_veh and new_veh.vehicle_type != old_veh.vehicle_type:
        raise HTTPException(status_code=400, detail="Replacement vehicle must match vehicle type.")

    conflict = has_time_conflict(
        db,
        lesson.scheduled_date,
        lesson.start_time,
        lesson.end_time,
        vehicle_id=new_vehicle_id,
        exclude_lesson_id=lesson.id,
    )
    if conflict:
        raise HTTPException(status_code=409, detail=conflict)

    lesson.replaced_from_vehicle_id = lesson.vehicle_id
    lesson.vehicle_id = new_veh.id

    learner = db.query(Learner).filter(Learner.id == lesson.learner_id).first()
    instructor = db.query(Instructor).filter(Instructor.id == lesson.instructor_id).first()

    msg = f"Vehicle updated for Lesson #{lesson.lesson_number} on {lesson.scheduled_date} ({lesson.start_time.strftime('%H:%M')}): moved from {old_veh.vehicle_code if old_veh else 'old vehicle'} to {new_veh.vehicle_code} ({new_veh.registration_no})."
    if learner and learner.user_id:
        notify_user(db, learner.user_id, "breakdown", "Lesson Vehicle Updated", msg)
    if instructor and instructor.user_id:
        notify_user(db, instructor.user_id, "breakdown", "Lesson Vehicle Reassigned", msg)

    db.commit()
    return {
        "lesson_id": lesson.id,
        "old_vehicle_code": old_veh.vehicle_code if old_veh else None,
        "new_vehicle_code": new_veh.vehicle_code,
        "notified": True,
    }


def trace_traffic_fine_driver(
    db: Session,
    vehicle_id: int,
    violation_date: date,
    incident_clock: Optional[str],
) -> tuple[Optional[int], Optional[int]]:
    """Trace which lesson & instructor were using a vehicle at the fine date/time."""
    lessons = (
        db.query(Lesson)
        .filter(
            Lesson.vehicle_id == vehicle_id,
            Lesson.scheduled_date == violation_date,
            Lesson.status.in_(["scheduled", "completed"]),
        )
        .all()
    )
    if incident_clock:
        try:
            hh, mm = map(int, incident_clock.split(":"))
            target_t = time(hh, mm)
            for lsn in lessons:
                if lsn.start_time <= target_t <= lsn.end_time:
                    return lsn.instructor_id, lsn.id
        except Exception:
            pass

    if len(lessons) == 1:
        return lessons[0].instructor_id, lessons[0].id

    # Fallback to assigned default instructor on the vehicle
    veh = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if veh and veh.assigned_instructor_id:
        return veh.assigned_instructor_id, None
    return None, None
