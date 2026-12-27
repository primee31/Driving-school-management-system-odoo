from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import (
    check_parent_consent_for_learner,
    get_current_user,
    get_role_name,
    hash_password,
    require_roles,
)
from app.models.crm_courses import Course, Enrollment
from app.models.finance_platform import Invoice
from app.models.identity import Instructor, Learner, Role, User
from app.models.licence_fleet import LicenceRecord
from app.models.scheduling import InstructorLeave, Lesson
from app.services.billing import calculate_invoice_totals, create_enrollment_invoice, next_invoice_number, record_payment
from app.services.common import get_setting_decimal, notify_roles, notify_user
from app.services.passwords import enforce_password_policy

router = APIRouter(tags=["Courses, Enrollments & Instructors"])


class CourseCreate(BaseModel):
    code: str
    name: str
    vehicle_type: str = "car"
    fee: Decimal
    total_lessons: int = Field(..., ge=1)
    lesson_duration_minutes: int = Field(..., ge=15, le=180)
    includes_pickup: bool = False
    includes_theory: bool = True
    road_signs_class_included: bool = False
    simulator_sessions_included: int = 0
    includes_licence_assistance: bool = False
    licence_service_fee: Decimal = Decimal("0.00")
    is_per_lesson: bool = False
    description: Optional[str] = None


class EnrollmentCreate(BaseModel):
    learner_id: int
    course_id: int
    preferred_instructor_id: Optional[int] = None
    govt_fee_amount: Optional[Decimal] = None
    discount_amount: Decimal = Decimal("0.00")
    initial_payment: Decimal = Decimal("0.00")
    payment_method: str = "upi"
    reference_no: Optional[str] = None


class SignaturePayload(BaseModel):
    signature_data: str = Field(..., min_length=20)


class ReviewPayload(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None


class ExtraLessonPurchase(BaseModel):
    quantity: int = Field(1, ge=1, le=20)
    payment_method: str = "upi"
    mark_paid: bool = False


class InstructorCreate(BaseModel):
    full_name: str
    email: str
    phone: str
    password: str = Field(..., min_length=8)
    gender: str = "male"
    shift_type: str = "both"
    specialization: str = "both"
    hourly_rate: Decimal = Decimal("300.00")
    license_number: Optional[str] = None
    experience_years: int = 3


class InstructorLeaveCreate(BaseModel):
    instructor_id: int
    leave_date: date
    shift: str = "full_day"  # morning / evening / full_day
    reason: Optional[str] = "Sick leave"


@router.get("/courses")
def list_courses(db: Session = Depends(get_db)):
    items = db.query(Course).filter(Course.is_active == True).order_by(Course.id).all()
    return [
        {
            "id": c.id,
            "code": c.code,
            "name": c.name,
            "vehicle_type": c.vehicle_type,
            "fee": float(c.fee),
            "total_lessons": c.total_lessons,
            "lesson_duration_minutes": c.lesson_duration_minutes,
            "includes_pickup": c.includes_pickup,
            "includes_theory": c.includes_theory,
            "road_signs_class_included": c.road_signs_class_included,
            "simulator_sessions_included": c.simulator_sessions_included,
            "includes_licence_assistance": c.includes_licence_assistance,
            "licence_service_fee": float(c.licence_service_fee),
            "is_per_lesson": c.is_per_lesson,
            "description": c.description,
        }
        for c in items
    ]


@router.post("/courses", status_code=201)
def create_course(
    payload: CourseCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    c = Course(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name}


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    fee: Optional[Decimal] = None
    total_lessons: Optional[int] = Field(None, ge=1)
    lesson_duration_minutes: Optional[int] = Field(None, ge=15, le=180)
    includes_pickup: Optional[bool] = None
    includes_theory: Optional[bool] = None
    road_signs_class_included: Optional[bool] = None
    simulator_sessions_included: Optional[int] = None
    includes_licence_assistance: Optional[bool] = None
    licence_service_fee: Optional[Decimal] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


@router.put("/courses/{course_id}")
def update_course(
    course_id: int,
    payload: CourseUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    c = db.query(Course).filter(Course.id == course_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Course not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(c, field, val)
    db.commit()
    return {"id": c.id, "name": c.name, "fee": float(c.fee)}


class InstructorUpdate(BaseModel):
    shift_type: Optional[str] = None
    specialization: Optional[str] = None
    hourly_rate: Optional[Decimal] = None
    is_available: Optional[bool] = None
    phone: Optional[str] = None


@router.put("/instructors/{instructor_id}")
def update_instructor(
    instructor_id: int,
    payload: InstructorUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    inst = db.query(Instructor).filter(Instructor.id == instructor_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Instructor not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(inst, field, val)
    db.commit()
    return {"id": inst.id, "hourly_rate": float(inst.hourly_rate), "shift_type": inst.shift_type}


@router.get("/enrollments")
def list_enrollments(
    learner_id: Optional[int] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    q = db.query(Enrollment)
    if role == "learner" and current_user.learner_profile:
        q = q.filter(Enrollment.learner_id == current_user.learner_profile.id)
    elif role == "parent":
        if not current_user.parent_profile:
            return []
        check_parent_consent_for_learner(db, current_user, current_user.parent_profile.learner_id)
        q = q.filter(Enrollment.learner_id == current_user.parent_profile.learner_id)
    elif role == "instructor":
        raise HTTPException(status_code=403, detail="Access denied.")
    elif learner_id:
        q = q.filter(Enrollment.learner_id == learner_id)

    if status:
        q = q.filter(Enrollment.status == status)

    courses = {c.id: c for c in db.query(Course).all()}
    learners = {l.id: l for l in db.query(Learner).all()}
    rows = q.order_by(Enrollment.id.desc()).all()
    return [
        {
            "id": e.id,
            "enrollment_code": e.enrollment_code,
            "learner_id": e.learner_id,
            "learner_name": learners[e.learner_id].full_name if e.learner_id in learners else "",
            "course_id": e.course_id,
            "course_name": courses[e.course_id].name if e.course_id in courses else "",
            "vehicle_type": courses[e.course_id].vehicle_type if e.course_id in courses else "car",
            "lesson_duration_minutes": courses[e.course_id].lesson_duration_minutes if e.course_id in courses else 45,
            "simulator_sessions_included": courses[e.course_id].simulator_sessions_included if e.course_id in courses else 0,
            "simulator_sessions_completed": e.simulator_sessions_completed,
            "enrolled_date": str(e.enrolled_date),
            "total_lessons": e.total_available_lessons,
            "base_lessons": e.total_lessons,
            "extra_lessons_purchased": e.extra_lessons_purchased,
            "completed_lessons": e.completed_lessons,
            "late_cancelled_lessons": e.late_cancelled_lessons,
            "remaining_lessons": e.remaining_lessons,
            "preferred_vehicle_id": e.preferred_vehicle_id,
            "status": e.status,
            "signed_at": e.signed_at.isoformat() if e.signed_at else None,
            "review_requested": e.review_requested,
            "review_rating": e.review_rating,
            "review_comment": e.review_comment,
            "next_course_offered_name": courses[e.next_course_offered_id].name if e.next_course_offered_id in courses else None,
        }
        for e in rows
    ]


@router.post("/enrollments", status_code=201)
def create_enrollment(
    payload: EnrollmentCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    learner = db.query(Learner).filter(Learner.id == payload.learner_id).first()
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not learner or not course:
        raise HTTPException(status_code=404, detail="Learner or course not found.")

    last = db.query(Enrollment).order_by(Enrollment.id.desc()).first()
    code = f"FG-E{((last.id + 1) if last else 1):04d}"
    enrollment = Enrollment(
        enrollment_code=code,
        learner_id=learner.id,
        course_id=course.id,
        preferred_instructor_id=payload.preferred_instructor_id,
        enrolled_date=date.today(),
        total_lessons=course.total_lessons,
        status="active",
    )
    db.add(enrollment)
    db.flush()

    inv = create_enrollment_invoice(
        db=db,
        learner=learner,
        enrollment=enrollment,
        course=course,
        govt_fee_amount=payload.govt_fee_amount,
        discount_amount=payload.discount_amount,
        initial_payment=payload.initial_payment,
        payment_method=payload.payment_method,
        reference_no=payload.reference_no,
        received_by_id=current_user.id,
    )
    if course.includes_licence_assistance:
        existing_lic = db.query(LicenceRecord).filter(LicenceRecord.learner_id == learner.id).first()
        if not existing_lic:
            db.add(
                LicenceRecord(
                    learner_id=learner.id,
                    enrollment_id=enrollment.id,
                    stage="docs_collected",
                    doc_verification_status="pending",
                )
            )
    db.commit()
    return {
        "enrollment_id": enrollment.id,
        "enrollment_code": code,
        "invoice_number": inv.invoice_number,
        "invoice_total": float(inv.total_amount),
    }


@router.post("/enrollments/{enrollment_id}/sign")
def sign_enrollment_form(
    enrollment_id: int,
    payload: SignaturePayload,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != e.learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    e.signature_data = payload.signature_data
    e.signed_at = datetime.now(timezone.utc)
    db.commit()
    return {"enrollment_id": e.id, "signed_at": e.signed_at.isoformat()}


@router.post("/enrollments/{enrollment_id}/simulator")
def complete_simulator_session(
    enrollment_id: int,
    _: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    course = db.query(Course).filter(Course.id == e.course_id).first()
    max_sim = course.simulator_sessions_included if course else 4
    if e.simulator_sessions_completed >= max_sim:
        raise HTTPException(status_code=400, detail="All simulator sessions are already completed.")
    e.simulator_sessions_completed += 1
    db.commit()
    return {"completed": e.simulator_sessions_completed, "included": max_sim}


@router.post("/enrollments/{enrollment_id}/extra-lessons")
def purchase_extra_lessons(
    enrollment_id: int,
    payload: ExtraLessonPurchase,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != e.learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    rate = get_setting_decimal(db, "extra_lesson_fee", "450")
    subtotal = rate * payload.quantity
    totals = calculate_invoice_totals(
        db=db,
        course_fee=Decimal("0.00"),
        extra_lesson_fee=subtotal,
        licence_service_fee=Decimal("0.00"),
        govt_fee_amount=Decimal("0.00"),
    )
    inv = Invoice(
        invoice_number=next_invoice_number(db),
        learner_id=e.learner_id,
        enrollment_id=e.id,
        issue_date=date.today(),
        due_date=date.today(),
        extra_lesson_fee=subtotal,
        taxable_amount=totals["taxable_amount"],
        gst_applicable=totals["gst_applicable"],
        gst_rate=totals["gst_rate"],
        gst_amount=totals["gst_amount"],
        govt_fee_amount=Decimal("0.00"),
        total_amount=totals["total_amount"],
        paid_amount=Decimal("0.00"),
        status="unpaid",
        notes=f"{payload.quantity} extra lesson(s) @ ₹{rate} each",
    )
    db.add(inv)
    db.flush()
    if payload.mark_paid:
        record_payment(
            db=db,
            invoice=inv,
            amount=totals["total_amount"],
            payment_method=payload.payment_method,
            payment_date=date.today(),
            received_by_id=current_user.id,
            notes=f"Paid for {payload.quantity} extra lesson(s)",
            auto_commit=False,
        )
    e.extra_lessons_purchased += payload.quantity
    if e.status == "completed":
        e.status = "active"
    db.commit()
    return {
        "enrollment_id": e.id,
        "extra_lessons_added": payload.quantity,
        "rate_per_lesson": float(rate),
        "invoice_number": inv.invoice_number,
        "invoice_total": float(inv.total_amount),
        "remaining_lessons": e.remaining_lessons,
    }


@router.post("/enrollments/{enrollment_id}/review")
def submit_review(
    enrollment_id: int,
    payload: ReviewPayload,
    current_user: User = Depends(require_roles("learner", "admin")),
    db: Session = Depends(get_db),
):
    e = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != e.learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    e.review_rating = payload.rating
    e.review_comment = payload.comment
    db.commit()
    return {"message": "Thank you for reviewing FirstGear Driving School!"}


@router.get("/instructors")
def list_instructors(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(Instructor).options(joinedload(Instructor.user)).order_by(Instructor.id).all()
    out = []
    for i in items:
        completed_lessons = (
            db.query(Lesson).filter(Lesson.instructor_id == i.id, Lesson.status == "completed").count()
        )
        upcoming_lessons = (
            db.query(Lesson)
            .filter(Lesson.instructor_id == i.id, Lesson.status == "scheduled", Lesson.scheduled_date >= date.today())
            .count()
        )
        out.append(
            {
                "id": i.id,
                "user_id": i.user_id,
                "employee_code": i.employee_code,
                "full_name": i.user.full_name if i.user else i.employee_code,
                "email": i.user.email if i.user else "",
                "phone": i.phone,
                "gender": i.gender,
                "shift_type": i.shift_type,
                "specialization": i.specialization,
                "hourly_rate": float(i.hourly_rate),
                "license_number": i.license_number,
                "experience_years": i.experience_years,
                "is_available": i.is_available,
                "completed_lessons": completed_lessons,
                "upcoming_lessons": upcoming_lessons,
            }
        )
    return out


@router.post("/instructors", status_code=201)
def create_instructor(
    payload: InstructorCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already exists.")
    try:
        enforce_password_policy(payload.password, email=email, full_name=payload.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    role = db.query(Role).filter(Role.name == "instructor").first()
    u = User(
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(u)
    db.flush()
    last = db.query(Instructor).order_by(Instructor.id.desc()).first()
    code = f"INST-{((last.id + 1) if last else 1):02d}"
    inst = Instructor(
        user_id=u.id,
        employee_code=code,
        gender=payload.gender,
        shift_type=payload.shift_type,
        specialization=payload.specialization,
        hourly_rate=payload.hourly_rate,
        license_number=payload.license_number,
        experience_years=payload.experience_years,
        phone=payload.phone.strip(),
        joining_date=date.today(),
    )
    db.add(inst)
    db.commit()
    return {"id": inst.id, "employee_code": code, "full_name": u.full_name}


@router.get("/instructors/leave")
def list_instructor_leaves(
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(InstructorLeave)
    if get_role_name(current_user) == "instructor" and current_user.instructor_profile:
        q = q.filter(InstructorLeave.instructor_id == current_user.instructor_profile.id)
    insts = {i.id: (i.user.full_name if i.user else i.employee_code) for i in db.query(Instructor).all()}
    return [
        {
            "id": lv.id,
            "instructor_id": lv.instructor_id,
            "instructor_name": insts.get(lv.instructor_id, ""),
            "leave_date": str(lv.leave_date),
            "shift": lv.shift,
            "reason": lv.reason,
            "status": lv.status,
        }
        for lv in q.order_by(InstructorLeave.leave_date.desc(), InstructorLeave.id.desc()).all()
    ]


@router.post("/instructors/leave", status_code=201)
def report_instructor_leave(
    payload: InstructorLeaveCreate,
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    if get_role_name(current_user) == "instructor":
        if not current_user.instructor_profile or current_user.instructor_profile.id != payload.instructor_id:
            raise HTTPException(status_code=403, detail="Instructors can only report leave for themselves.")
    inst = db.query(Instructor).filter(Instructor.id == payload.instructor_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Instructor not found.")
    leave = InstructorLeave(
        instructor_id=inst.id,
        leave_date=payload.leave_date,
        shift=payload.shift,
        reason=payload.reason,
        status="reported",
    )
    db.add(leave)
    affected = (
        db.query(Lesson)
        .filter(
            Lesson.instructor_id == inst.id,
            Lesson.scheduled_date == payload.leave_date,
            Lesson.status == "scheduled",
        )
        .all()
    )
    if payload.shift == "morning":
        affected = [l for l in affected if l.start_time.hour < 13]
    elif payload.shift == "evening":
        affected = [l for l in affected if l.start_time.hour >= 13]

    notify_roles(
        db,
        ["admin", "staff"],
        "leave",
        f"Instructor Leave: {inst.user.full_name if inst.user else inst.employee_code}",
        f"{payload.shift.replace('_',' ').title()} leave on {payload.leave_date} ({payload.reason}). {len(affected)} lesson(s) need cover.",
    )
    db.commit()
    return {
        "leave_id": leave.id,
        "affected_lessons": [
            {
                "lesson_id": l.id,
                "start_time": l.start_time.strftime("%H:%M"),
                "end_time": l.end_time.strftime("%H:%M"),
                "learner_id": l.learner_id,
            }
            for l in affected
        ],
    }
