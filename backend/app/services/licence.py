import calendar
from datetime import date, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.crm_courses import Course, Enrollment
from app.models.identity import Learner
from app.models.licence_fleet import LicenceRecord, RTOTest, Vehicle
from app.services.common import get_setting_int, notify_roles, notify_user


def add_months(d: date, months: int) -> date:
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def compute_ll_dates(db: Session, issue_date: date) -> tuple[date, date]:
    wait_days = get_setting_int(db, "ll_test_wait_days", 30)
    validity_months = get_setting_int(db, "ll_validity_months", 6)
    eligible_date = issue_date + timedelta(days=wait_days)
    expiry_date = add_months(issue_date, validity_months)
    return eligible_date, expiry_date


def book_rto_test(
    db: Session,
    record: LicenceRecord,
    test_date: date,
    test_slot: Optional[str] = "09:30 AM",
    requested_vehicle_id: Optional[int] = None,
) -> RTOTest:
    if not record.ll_issue_date:
        raise HTTPException(
            status_code=400,
            detail="Learner's Licence issue date must be recorded before booking an RTO driving test.",
        )

    eligible_date, expiry_date = compute_ll_dates(db, record.ll_issue_date)
    if record.ll_expiry_date is None:
        record.ll_expiry_date = expiry_date

    if test_date < eligible_date:
        wait_days = get_setting_int(db, "ll_test_wait_days", 30)
        raise HTTPException(
            status_code=400,
            detail=f"RTO rule: Driving test cannot be booked less than {wait_days} days after LL issue ({record.ll_issue_date}). Earliest eligible date: {eligible_date}.",
        )
    if test_date > record.ll_expiry_date:
        raise HTTPException(
            status_code=400,
            detail=f"Learner's Licence expires on {record.ll_expiry_date}. Renew LL before scheduling a driving test on {test_date}.",
        )

    # Try to assign the exact car the learner practised in
    enrollment = (
        db.query(Enrollment).filter(Enrollment.id == record.enrollment_id).first()
        if record.enrollment_id
        else db.query(Enrollment)
        .filter(Enrollment.learner_id == record.learner_id)
        .order_by(Enrollment.id.desc())
        .first()
    )

    preferred_vehicle_id = enrollment.preferred_vehicle_id if enrollment else None
    assigned_vehicle_id = requested_vehicle_id
    used_preferred = False

    if assigned_vehicle_id is None and preferred_vehicle_id:
        pref_v = db.query(Vehicle).filter(Vehicle.id == preferred_vehicle_id).first()
        if pref_v and pref_v.status in ("available", "in_use"):
            # Check not already allocated to another RTO test on same date/slot
            clash = (
                db.query(RTOTest)
                .filter(
                    RTOTest.assigned_vehicle_id == pref_v.id,
                    RTOTest.test_date == test_date,
                    RTOTest.result == "pending",
                )
                .first()
            )
            if not clash:
                assigned_vehicle_id = pref_v.id
                used_preferred = True
    elif assigned_vehicle_id and assigned_vehicle_id == preferred_vehicle_id:
        used_preferred = True

    attempt = (
        db.query(RTOTest).filter(RTOTest.licence_record_id == record.id).count() + 1
    )

    test = RTOTest(
        licence_record_id=record.id,
        learner_id=record.learner_id,
        attempt_number=attempt,
        test_date=test_date,
        test_slot=test_slot,
        assigned_vehicle_id=assigned_vehicle_id,
        used_preferred_vehicle=used_preferred,
        result="pending",
    )
    db.add(test)
    record.stage = "test_booked"

    learner = db.query(Learner).filter(Learner.id == record.learner_id).first()
    if learner and learner.user_id:
        veh_note = ""
        if assigned_vehicle_id:
            v = db.query(Vehicle).filter(Vehicle.id == assigned_vehicle_id).first()
            if v:
                veh_note = f" Assigned vehicle: {v.vehicle_code} ({'your practice car!' if used_preferred else v.registration_no})."
        notify_user(
            db,
            learner.user_id,
            "licence",
            "RTO Driving Test Booked",
            f"Attempt #{attempt} scheduled for {test_date} ({test_slot or 'TBD'}) at {record.rto_office}.{veh_note}",
        )

    db.commit()
    db.refresh(test)
    return test


def record_rto_result(
    db: Session,
    test: RTOTest,
    result: str,
    dl_number: Optional[str] = None,
    extra_lessons_recommended: int = 0,
    examiner_notes: Optional[str] = None,
) -> dict:
    record = db.query(LicenceRecord).filter(LicenceRecord.id == test.licence_record_id).first()
    learner = db.query(Learner).filter(Learner.id == test.learner_id).first()
    enrollment = (
        db.query(Enrollment).filter(Enrollment.id == record.enrollment_id).first()
        if record and record.enrollment_id
        else None
    )

    test.result = result
    test.extra_lessons_recommended = extra_lessons_recommended
    test.examiner_notes = examiner_notes

    next_course = None
    if result == "passed":
        record.stage = "dl_obtained"
        record.dl_obtained_date = date.today()
        if dl_number:
            record.dl_number = dl_number
        if learner:
            learner.has_permanent_dl = True
        if enrollment:
            enrollment.review_requested = True
            enrollment.status = "completed"
            # Suggest next course (e.g. car -> two-wheeler or refresher)
            current_course = db.query(Course).filter(Course.id == enrollment.course_id).first()
            target_code = "TWO_WHEELER" if (current_course and current_course.vehicle_type == "car") else "CAR_LICENCE"
            next_course = db.query(Course).filter(Course.code == target_code).first()
            if next_course:
                enrollment.next_course_offered_id = next_course.id
        if learner and learner.user_id:
            offer = f" Ready for your next step? Explore {next_course.name}!" if next_course else ""
            notify_user(
                db,
                learner.user_id,
                "review",
                "Congratulations! Driving Test Passed",
                f"You passed your RTO driving test on attempt #{test.attempt_number}! Please leave us a quick review.{offer}",
            )
    elif result == "failed":
        record.stage = "retest_needed"
        if learner and learner.user_id:
            rec_msg = f" We recommend {extra_lessons_recommended} extra practice lesson(s) before your retest." if extra_lessons_recommended > 0 else ""
            notify_user(
                db,
                learner.user_id,
                "licence",
                "Retest Needed — Don't Worry!",
                f"RTO test attempt #{test.attempt_number} did not clear.{rec_msg} Our team will help book a new test date.",
            )
        notify_roles(
            db,
            ["admin", "staff"],
            "licence",
            "RTO Retest Follow-up",
            f"{learner.full_name if learner else 'Learner'} needs a retest after attempt #{test.attempt_number} ({extra_lessons_recommended} extra lessons recommended).",
        )

    db.commit()
    return {
        "test_id": test.id,
        "result": test.result,
        "stage": record.stage if record else None,
        "review_requested": enrollment.review_requested if enrollment else False,
        "next_course_offered": next_course.name if next_course else None,
    }
