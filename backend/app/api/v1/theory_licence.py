import random
from datetime import date, timedelta
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    check_parent_consent_for_learner,
    get_current_user,
    get_role_name,
    require_roles,
)
from app.models.crm_courses import Enrollment
from app.models.identity import Learner, User
from app.models.licence_fleet import LicenceRecord, RTOTest, Vehicle
from app.models.theory import MockTest, Question, TestResult
from app.services.common import get_setting_int
from app.services.licence import book_rto_test, compute_ll_dates, record_rto_result

router = APIRouter(tags=["Theory Tests & Licence/RTO"])


class QuestionCreate(BaseModel):
    category: str = "road_signs"
    sign_code: Optional[str] = None
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str = Field(..., pattern="^[ABCD]$")
    explanation: Optional[str] = None


class SubmitTestRequest(BaseModel):
    answers: Dict[str, str]  # {question_id: "A"}
    time_taken_seconds: int = 0


class LicenceCreate(BaseModel):
    learner_id: int
    enrollment_id: Optional[int] = None
    rto_office: str = "MH-12 Pune RTO"
    ll_application_no: Optional[str] = None
    notes: Optional[str] = None


class LicenceUpdate(BaseModel):
    stage: Optional[str] = None
    doc_verification_status: Optional[str] = None
    ll_application_no: Optional[str] = None
    ll_number: Optional[str] = None
    ll_issue_date: Optional[date] = None
    dl_number: Optional[str] = None
    notes: Optional[str] = None


class RTOTestBookRequest(BaseModel):
    licence_record_id: int
    test_date: date
    test_slot: Optional[str] = "09:30 AM"
    assigned_vehicle_id: Optional[int] = None


class RTOTestResultRequest(BaseModel):
    result: str = Field(..., pattern="^(passed|failed|absent)$")
    dl_number: Optional[str] = None
    extra_lessons_recommended: int = Field(0, ge=0, le=20)
    examiner_notes: Optional[str] = None


# ------------------------------------------------------------------ Theory & Mock Tests

@router.get("/mock-tests/questions")
def list_questions(
    category: Optional[str] = None,
    _: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(Question).filter(Question.is_active == True)
    if category:
        q = q.filter(Question.category == category)
    return [
        {
            "id": x.id,
            "category": x.category,
            "sign_code": x.sign_code,
            "question_text": x.question_text,
            "option_a": x.option_a,
            "option_b": x.option_b,
            "option_c": x.option_c,
            "option_d": x.option_d,
            "correct_option": x.correct_option,
            "explanation": x.explanation,
        }
        for x in q.order_by(Question.id.desc()).all()
    ]


@router.post("/mock-tests/questions", status_code=201)
def create_question(
    payload: QuestionCreate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    q = Question(**payload.model_dump())
    db.add(q)
    db.commit()
    db.refresh(q)
    return {"id": q.id}


@router.delete("/mock-tests/questions/{question_id}")
def delete_question(
    question_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    q.is_active = False
    db.commit()
    return {"id": q.id, "deleted": True}


@router.get("/mock-tests")
def list_mock_tests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tests = db.query(MockTest).filter(MockTest.is_active == True).order_by(MockTest.id).all()
    learner_id = current_user.learner_profile.id if current_user.learner_profile else None
    out = []
    for t in tests:
        last_res = None
        if learner_id:
            last_res = (
                db.query(TestResult)
                .filter(TestResult.mock_test_id == t.id, TestResult.learner_id == learner_id)
                .order_by(TestResult.id.desc())
                .first()
            )
        out.append(
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "category": t.category,
                "question_count": t.question_count,
                "duration_minutes": t.duration_minutes,
                "pass_percentage": t.pass_percentage,
                "last_score": last_res.score_percentage if last_res else None,
                "last_passed": last_res.passed if last_res else None,
            }
        )
    return out


@router.post("/mock-tests/{test_id}/start")
def start_mock_test(
    test_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mt = db.query(MockTest).filter(MockTest.id == test_id).first()
    if not mt:
        raise HTTPException(status_code=404, detail="Mock test not found.")
    q = db.query(Question).filter(Question.is_active == True)
    if mt.category and mt.category != "mixed":
        q = q.filter(Question.category == mt.category)
    pool = q.all()
    if not pool:
        raise HTTPException(status_code=400, detail="No questions available for this test.")
    selected = random.sample(pool, min(mt.question_count, len(pool)))
    return {
        "mock_test_id": mt.id,
        "title": mt.title,
        "duration_minutes": mt.duration_minutes,
        "pass_percentage": mt.pass_percentage,
        "questions": [
            {
                "id": x.id,
                "category": x.category,
                "sign_code": x.sign_code,
                "question_text": x.question_text,
                "option_a": x.option_a,
                "option_b": x.option_b,
                "option_c": x.option_c,
                "option_d": x.option_d,
            }
            for x in selected
        ],
    }


@router.post("/mock-tests/{test_id}/submit")
def submit_mock_test(
    test_id: int,
    payload: SubmitTestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mt = db.query(MockTest).filter(MockTest.id == test_id).first()
    if not mt:
        raise HTTPException(status_code=404, detail="Mock test not found.")
    learner_id = current_user.learner_profile.id if current_user.learner_profile else None

    q_ids = []
    for k in payload.answers.keys():
        try:
            q_ids.append(int(k))
        except (ValueError, TypeError):
            continue
    questions = db.query(Question).filter(Question.id.in_(q_ids)).all() if q_ids else []
    q_map = {q.id: q for q in questions}

    correct = 0
    review = []
    for q_id, q in q_map.items():
        chosen = payload.answers.get(str(q_id), "").upper()
        is_ok = chosen == q.correct_option
        if is_ok:
            correct += 1
        review.append(
            {
                "question_id": q_id,
                "question_text": q.question_text,
                "chosen": chosen,
                "correct_option": q.correct_option,
                "is_correct": is_ok,
                "explanation": q.explanation,
            }
        )

    total = max(len(questions), mt.question_count) if payload.answers else mt.question_count
    # Score strictly against answered + unanswered expected test length when valid
    if len(questions) > 0 and len(questions) <= mt.question_count:
        total = mt.question_count
    else:
        total = len(questions)
    pct = round((correct / total) * 100) if total > 0 else 0
    passed = pct >= mt.pass_percentage

    if learner_id:
        res = TestResult(
            mock_test_id=mt.id,
            learner_id=learner_id,
            total_questions=total,
            correct_answers=correct,
            score_percentage=pct,
            passed=passed,
            time_taken_seconds=payload.time_taken_seconds,
            answers_json=payload.answers,
        )
        db.add(res)
        db.commit()

    return {
        "total_questions": total,
        "correct_answers": correct,
        "score_percentage": pct,
        "pass_percentage": mt.pass_percentage,
        "passed": passed,
        "readiness_label": "Ready for Real LL Test!" if pct >= 80 else ("Borderline — Practice More" if passed else "Needs Revision"),
        "review": review,
    }


@router.get("/mock-tests/results")
def list_test_results(
    learner_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    q = db.query(TestResult)
    if role == "learner" and current_user.learner_profile:
        q = q.filter(TestResult.learner_id == current_user.learner_profile.id)
    elif role == "parent":
        if not current_user.parent_profile:
            return []
        check_parent_consent_for_learner(db, current_user, current_user.parent_profile.learner_id)
        q = q.filter(TestResult.learner_id == current_user.parent_profile.learner_id)
    elif learner_id:
        q = q.filter(TestResult.learner_id == learner_id)

    tests = {t.id: t.title for t in db.query(MockTest).all()}
    learners = {l.id: l.full_name for l in db.query(Learner).all()}
    return [
        {
            "id": r.id,
            "mock_test_title": tests.get(r.mock_test_id, "Mock Test"),
            "learner_id": r.learner_id,
            "learner_name": learners.get(r.learner_id, ""),
            "total_questions": r.total_questions,
            "correct_answers": r.correct_answers,
            "score_percentage": r.score_percentage,
            "passed": r.passed,
            "time_taken_seconds": r.time_taken_seconds,
            "taken_at": r.taken_at.isoformat() if r.taken_at else None,
        }
        for r in q.order_by(TestResult.id.desc()).limit(100).all()
    ]


# ------------------------------------------------------------------ Licence & RTO Tracking

@router.get("/licence/records")
def list_licence_records(
    stage: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    q = db.query(LicenceRecord)
    if role == "learner" and current_user.learner_profile:
        q = q.filter(LicenceRecord.learner_id == current_user.learner_profile.id)
    elif role == "parent":
        if not current_user.parent_profile:
            return []
        check_parent_consent_for_learner(db, current_user, current_user.parent_profile.learner_id)
        q = q.filter(LicenceRecord.learner_id == current_user.parent_profile.learner_id)
    elif role == "instructor":
        raise HTTPException(status_code=403, detail="Instructors cannot access learner licence records.")
    if stage:
        q = q.filter(LicenceRecord.stage == stage)

    learners = {l.id: l for l in db.query(Learner).all()}
    enrollments = {e.id: e for e in db.query(Enrollment).all()}
    vehicles = {v.id: v for v in db.query(Vehicle).all()}
    alert_days = get_setting_int(db, "ll_expiry_alert_days", 30)
    today = date.today()

    out = []
    for rec in q.order_by(LicenceRecord.id.desc()).all():
        lrn = learners.get(rec.learner_id)
        enr = enrollments.get(rec.enrollment_id) if rec.enrollment_id else None
        pref_v = vehicles.get(enr.preferred_vehicle_id) if enr and enr.preferred_vehicle_id else None
        tests = db.query(RTOTest).filter(RTOTest.licence_record_id == rec.id).order_by(RTOTest.attempt_number.desc()).all()

        eligible_date = None
        expiring_soon = False
        days_to_expiry = None
        if rec.ll_issue_date:
            eligible_date, _ = compute_ll_dates(db, rec.ll_issue_date)
        if rec.ll_expiry_date:
            days_to_expiry = (rec.ll_expiry_date - today).days
            expiring_soon = 0 <= days_to_expiry <= alert_days and rec.stage != "dl_obtained"

        out.append(
            {
                "id": rec.id,
                "learner_id": rec.learner_id,
                "learner_name": lrn.full_name if lrn else "",
                "learner_phone": lrn.phone if lrn else "",
                "enrollment_id": rec.enrollment_id,
                "preferred_vehicle_code": pref_v.vehicle_code if pref_v else None,
                "preferred_vehicle_id": pref_v.id if pref_v else None,
                "stage": rec.stage,
                "doc_verification_status": rec.doc_verification_status,
                "ll_application_no": rec.ll_application_no,
                "ll_number": rec.ll_number,
                "ll_issue_date": str(rec.ll_issue_date) if rec.ll_issue_date else None,
                "ll_expiry_date": str(rec.ll_expiry_date) if rec.ll_expiry_date else None,
                "eligible_test_date": str(eligible_date) if eligible_date else None,
                "days_to_expiry": days_to_expiry,
                "expiring_soon": expiring_soon,
                "dl_number": rec.dl_number,
                "dl_obtained_date": str(rec.dl_obtained_date) if rec.dl_obtained_date else None,
                "rto_office": rec.rto_office,
                "notes": rec.notes,
                "tests": [
                    {
                        "id": t.id,
                        "attempt_number": t.attempt_number,
                        "test_date": str(t.test_date),
                        "test_slot": t.test_slot,
                        "assigned_vehicle_code": vehicles[t.assigned_vehicle_id].vehicle_code if t.assigned_vehicle_id in vehicles else None,
                        "used_preferred_vehicle": t.used_preferred_vehicle,
                        "result": t.result,
                        "extra_lessons_recommended": t.extra_lessons_recommended,
                        "examiner_notes": t.examiner_notes,
                    }
                    for t in tests
                ],
            }
        )
    return out


@router.post("/licence/records", status_code=201)
def create_licence_record(
    payload: LicenceCreate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    rec = LicenceRecord(
        learner_id=payload.learner_id,
        enrollment_id=payload.enrollment_id,
        rto_office=payload.rto_office,
        ll_application_no=payload.ll_application_no,
        notes=payload.notes,
        stage="ll_applied" if payload.ll_application_no else "docs_collected",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "stage": rec.stage}


@router.patch("/licence/records/{record_id}")
def update_licence_record(
    record_id: int,
    payload: LicenceUpdate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    rec = db.query(LicenceRecord).filter(LicenceRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Licence record not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(rec, k, v)
    if "ll_issue_date" in data and data["ll_issue_date"]:
        eligible, expiry = compute_ll_dates(db, data["ll_issue_date"])
        rec.ll_expiry_date = expiry
        if rec.stage in ("docs_collected", "ll_applied"):
            rec.stage = "eligible_for_test" if date.today() >= eligible else "ll_issued"
    if data.get("dl_number"):
        rec.stage = "dl_obtained"
        rec.dl_obtained_date = date.today()
    db.commit()
    return {
        "id": rec.id,
        "stage": rec.stage,
        "ll_expiry_date": str(rec.ll_expiry_date) if rec.ll_expiry_date else None,
    }


@router.get("/licence/alerts/expiring")
def get_expiring_ll_alerts(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    alert_days = get_setting_int(db, "ll_expiry_alert_days", 30)
    horizon = date.today() + timedelta(days=alert_days)
    records = (
        db.query(LicenceRecord)
        .filter(
            LicenceRecord.ll_expiry_date != None,
            LicenceRecord.ll_expiry_date <= horizon,
            LicenceRecord.stage != "dl_obtained",
        )
        .all()
    )
    learners = {l.id: l.full_name for l in db.query(Learner).all()}
    return [
        {
            "record_id": r.id,
            "learner_name": learners.get(r.learner_id, ""),
            "ll_number": r.ll_number,
            "ll_expiry_date": str(r.ll_expiry_date),
            "days_remaining": (r.ll_expiry_date - date.today()).days,
        }
        for r in records
    ]


@router.post("/licence/rto-tests", status_code=201)
def schedule_rto_test(
    payload: RTOTestBookRequest,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    rec = db.query(LicenceRecord).filter(LicenceRecord.id == payload.licence_record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Licence record not found.")
    t = book_rto_test(
        db=db,
        record=rec,
        test_date=payload.test_date,
        test_slot=payload.test_slot,
        requested_vehicle_id=payload.assigned_vehicle_id,
    )
    return {
        "id": t.id,
        "attempt_number": t.attempt_number,
        "test_date": str(t.test_date),
        "assigned_vehicle_id": t.assigned_vehicle_id,
        "used_preferred_vehicle": t.used_preferred_vehicle,
    }


@router.patch("/licence/rto-tests/{test_id}/result")
def update_rto_test_result(
    test_id: int,
    payload: RTOTestResultRequest,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    t = db.query(RTOTest).filter(RTOTest.id == test_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="RTO test not found.")
    return record_rto_result(
        db=db,
        test=t,
        result=payload.result,
        dl_number=payload.dl_number,
        extra_lessons_recommended=payload.extra_lessons_recommended,
        examiner_notes=payload.examiner_notes,
    )
