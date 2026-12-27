import re
import secrets
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    check_parent_consent_for_learner,
    get_current_user,
    get_role_name,
    hash_password,
    require_roles,
    write_audit_log,
)
from app.models.crm_courses import Course, Enrollment, Enquiry
from app.models.finance_platform import Invoice, Payment
from app.models.identity import Document, Learner, Parent, Role, User
from app.models.licence_fleet import LicenceRecord, RTOTest
from app.models.scheduling import Lesson, LessonProgress
from app.models.theory import TestResult
from app.services.billing import create_enrollment_invoice
from app.services.passwords import enforce_password_policy, generate_compliant_password

router = APIRouter(tags=["CRM & Learners"])
settings = get_settings()

ALLOWED_DOC_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}


class EnquiryCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=20)
    email: Optional[str] = None
    age: Optional[int] = Field(None, ge=16, le=90)
    address: Optional[str] = None
    pickup_address: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    source: str = "call"  # call/walk_in/whatsapp/website
    interested_course_id: Optional[int] = None
    vehicle_preference: str = "car"
    has_existing_ll: bool = False
    prefer_woman_instructor: bool = False
    wants_trial: bool = False
    trial_lesson_date: Optional[date] = None
    notes: Optional[str] = None
    follow_up_date: Optional[date] = None


class EnquiryUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    follow_up_date: Optional[date] = None
    trial_lesson_date: Optional[date] = None
    trial_status: Optional[str] = None
    interested_course_id: Optional[int] = None


class ConvertEnquiryRequest(BaseModel):
    course_id: int
    initial_payment: Decimal = Decimal("0.00")
    payment_method: str = "upi"
    reference_no: Optional[str] = None
    govt_fee_amount: Optional[Decimal] = None
    create_portal_login: bool = True
    portal_password: Optional[str] = Field(None, min_length=8)


class LearnerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=20)
    email: Optional[str] = None
    age: Optional[int] = Field(None, ge=16, le=90)
    gender: Optional[str] = None
    address: Optional[str] = None
    pickup_address: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    vehicle_preference: str = "car"
    prefer_woman_instructor: bool = False
    has_existing_ll: bool = False
    existing_ll_number: Optional[str] = None
    emergency_contact: Optional[str] = None
    create_portal_login: bool = True
    portal_password: Optional[str] = Field(None, min_length=8)


class LearnerUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    pickup_address: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    vehicle_preference: Optional[str] = None
    prefer_woman_instructor: Optional[bool] = None
    has_existing_ll: Optional[bool] = None
    existing_ll_number: Optional[str] = None
    emergency_contact: Optional[str] = None


class ParentLinkRequest(BaseModel):
    full_name: str
    email: str
    phone: str
    password: Optional[str] = Field(None, min_length=8)
    relationship_type: str = "parent"
    consent_granted: bool = True


def _next_learner_code(db: Session) -> str:
    last = db.query(Learner).order_by(Learner.id.desc()).first()
    return f"FG-L{((last.id + 1) if last else 1):04d}"


def _next_enrollment_code(db: Session) -> str:
    last = db.query(Enrollment).order_by(Enrollment.id.desc()).first()
    return f"FG-E{((last.id + 1) if last else 1):04d}"


@router.get("/enquiries")
def list_enquiries(
    status: Optional[str] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(Enquiry)
    if status:
        q = q.filter(Enquiry.status == status)
    if source:
        q = q.filter(Enquiry.source == source)
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(or_(Enquiry.full_name.ilike(s), Enquiry.phone.ilike(s), Enquiry.email.ilike(s)))
    total = q.count()
    items = q.order_by(Enquiry.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    courses = {c.id: c.name for c in db.query(Course).all()}
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": e.id,
                "full_name": e.full_name,
                "phone": e.phone,
                "email": e.email,
                "age": e.age,
                "address": e.address,
                "pickup_address": e.pickup_address,
                "preferred_time_slot": e.preferred_time_slot,
                "source": e.source,
                "interested_course_id": e.interested_course_id,
                "interested_course_name": courses.get(e.interested_course_id),
                "vehicle_preference": e.vehicle_preference,
                "has_existing_ll": e.has_existing_ll,
                "prefer_woman_instructor": e.prefer_woman_instructor,
                "wants_trial": e.wants_trial,
                "trial_lesson_date": str(e.trial_lesson_date) if e.trial_lesson_date else None,
                "trial_status": e.trial_status,
                "status": e.status,
                "notes": e.notes,
                "follow_up_date": str(e.follow_up_date) if e.follow_up_date else None,
                "converted_learner_id": e.converted_learner_id,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in items
        ],
    }


@router.post("/enquiries", status_code=201)
def create_enquiry(
    payload: EnquiryCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    status_val = "trial_scheduled" if payload.wants_trial and payload.trial_lesson_date else "new"
    enq = Enquiry(
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email.lower().strip() if payload.email else None,
        age=payload.age,
        address=payload.address,
        pickup_address=payload.pickup_address,
        preferred_time_slot=payload.preferred_time_slot,
        source=payload.source,
        interested_course_id=payload.interested_course_id,
        vehicle_preference=payload.vehicle_preference,
        has_existing_ll=payload.has_existing_ll,
        prefer_woman_instructor=payload.prefer_woman_instructor,
        wants_trial=payload.wants_trial,
        trial_lesson_date=payload.trial_lesson_date,
        trial_status="scheduled" if payload.wants_trial and payload.trial_lesson_date else None,
        status=status_val,
        notes=payload.notes,
        follow_up_date=payload.follow_up_date,
        assigned_to_id=current_user.id,
    )
    db.add(enq)
    db.commit()
    db.refresh(enq)
    return {"id": enq.id, "status": enq.status, "message": "Enquiry recorded successfully."}


@router.patch("/enquiries/{enquiry_id}")
def update_enquiry(
    enquiry_id: int,
    payload: EnquiryUpdate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    enq = db.query(Enquiry).filter(Enquiry.id == enquiry_id).first()
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(enq, field, val)
    db.commit()
    return {"id": enq.id, "status": enq.status}


@router.post("/enquiries/{enquiry_id}/convert", status_code=201)
def convert_enquiry_to_learner(
    enquiry_id: int,
    payload: ConvertEnquiryRequest,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    """Zero-reentry conversion from Enquiry -> Learner -> Enrollment -> Invoice -> LicenceRecord."""
    enq = db.query(Enquiry).filter(Enquiry.id == enquiry_id).first()
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    if enq.status == "converted" and enq.converted_learner_id:
        raise HTTPException(status_code=400, detail="This enquiry is already converted.")
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    # Reuse existing learner if same phone
    learner = db.query(Learner).filter(Learner.phone == enq.phone).first()
    if not learner:
        portal_user_id = None
        if payload.create_portal_login and enq.email:
            existing_u = db.query(User).filter(User.email == enq.email.lower()).first()
            if existing_u:
                portal_user_id = existing_u.id
            else:
                role = db.query(Role).filter(Role.name == "learner").first()
                try:
                    conv_pw = (
                        enforce_password_policy(payload.portal_password, email=enq.email, full_name=enq.full_name)
                        if payload.portal_password
                        else generate_compliant_password()
                    )
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc))
                new_u = User(
                    role_id=role.id,
                    full_name=enq.full_name,
                    email=enq.email.lower(),
                    phone=enq.phone,
                    password_hash=hash_password(conv_pw),
                    is_active=True,
                )
                db.add(new_u)
                db.flush()
                portal_user_id = new_u.id

        learner = Learner(
            user_id=portal_user_id,
            learner_code=_next_learner_code(db),
            full_name=enq.full_name,
            email=enq.email,
            phone=enq.phone,
            age=enq.age,
            address=enq.address,
            pickup_address=enq.pickup_address,
            preferred_time_slot=enq.preferred_time_slot,
            vehicle_preference=enq.vehicle_preference,
            prefer_woman_instructor=enq.prefer_woman_instructor,
            has_existing_ll=enq.has_existing_ll,
            converted_from_enquiry_id=enq.id,
        )
        db.add(learner)
        db.flush()

    enrollment = Enrollment(
        enrollment_code=_next_enrollment_code(db),
        learner_id=learner.id,
        course_id=course.id,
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
        initial_payment=payload.initial_payment,
        payment_method=payload.payment_method,
        reference_no=payload.reference_no,
        received_by_id=current_user.id,
    )

    if course.includes_licence_assistance or not learner.has_existing_ll:
        db.add(
            LicenceRecord(
                learner_id=learner.id,
                enrollment_id=enrollment.id,
                stage="docs_collected",
                doc_verification_status="pending",
            )
        )

    enq.status = "converted"
    enq.converted_learner_id = learner.id
    db.commit()
    return {
        "message": f"{learner.full_name} converted and enrolled in {course.name} with zero re-entry!",
        "learner_id": learner.id,
        "learner_code": learner.learner_code,
        "enrollment_id": enrollment.id,
        "invoice_number": inv.invoice_number,
        "invoice_total": float(inv.total_amount),
    }


@router.get("/learners")
def list_learners(
    search: Optional[str] = None,
    has_ll: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(Learner)
    role = get_role_name(current_user)
    if role == "instructor" and current_user.instructor_profile:
        inst_learner_ids = [
            row[0]
            for row in db.query(Lesson.learner_id)
            .filter(Lesson.instructor_id == current_user.instructor_profile.id)
            .distinct()
            .all()
        ]
        # Instructors can view learners they teach or have progress records for
        q = q.filter(Learner.id.in_(inst_learner_ids)) if inst_learner_ids else q.filter(Learner.id == -1)

    if has_ll is not None:
        q = q.filter(Learner.has_existing_ll == has_ll)
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Learner.full_name.ilike(s),
                Learner.phone.ilike(s),
                Learner.learner_code.ilike(s),
                Learner.email.ilike(s),
            )
        )
    total = q.count()
    items = q.order_by(Learner.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    courses = {c.id: c.name for c in db.query(Course).all()}

    results = []
    for l in items:
        active_e = (
            db.query(Enrollment)
            .filter(Enrollment.learner_id == l.id)
            .order_by(Enrollment.id.desc())
            .first()
        )
        doc_count = db.query(Document).filter(Document.learner_id == l.id).count()
        results.append(
            {
                "id": l.id,
                "learner_code": l.learner_code,
                "full_name": l.full_name,
                "email": l.email,
                "phone": l.phone,
                "age": l.age,
                "gender": l.gender,
                "address": l.address,
                "pickup_address": l.pickup_address,
                "preferred_time_slot": l.preferred_time_slot,
                "vehicle_preference": l.vehicle_preference,
                "prefer_woman_instructor": l.prefer_woman_instructor,
                "has_existing_ll": l.has_existing_ll,
                "has_permanent_dl": l.has_permanent_dl,
                "doc_count": doc_count,
                "active_course": courses.get(active_e.course_id) if active_e else None,
                "remaining_lessons": active_e.remaining_lessons if active_e else 0,
                "completed_lessons": active_e.completed_lessons if active_e else 0,
                "total_lessons": active_e.total_available_lessons if active_e else 0,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
        )
    return {"total": total, "page": page, "page_size": page_size, "items": results}


@router.post("/learners", status_code=201)
def create_learner(
    payload: LearnerCreate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    if db.query(Learner).filter(Learner.phone == payload.phone.strip()).first():
        raise HTTPException(status_code=400, detail="Learner with this phone number already exists.")
    portal_user_id = None
    if payload.create_portal_login and payload.email:
        email = payload.email.lower().strip()
        if db.query(User).filter(User.email == email).first():
            raise HTTPException(status_code=400, detail="Portal login email is already in use.")
        role = db.query(Role).filter(Role.name == "learner").first()
        try:
            chosen_pw = (
                enforce_password_policy(payload.portal_password, email=email, full_name=payload.full_name)
                if payload.portal_password
                else generate_compliant_password()
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        u = User(
            role_id=role.id,
            full_name=payload.full_name.strip(),
            email=email,
            phone=payload.phone.strip(),
            password_hash=hash_password(chosen_pw),
            is_active=True,
        )
        db.add(u)
        db.flush()
        portal_user_id = u.id

    learner = Learner(
        user_id=portal_user_id,
        learner_code=_next_learner_code(db),
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip() if payload.email else None,
        phone=payload.phone.strip(),
        age=payload.age,
        gender=payload.gender,
        address=payload.address,
        pickup_address=payload.pickup_address,
        preferred_time_slot=payload.preferred_time_slot,
        vehicle_preference=payload.vehicle_preference,
        prefer_woman_instructor=payload.prefer_woman_instructor,
        has_existing_ll=payload.has_existing_ll,
        existing_ll_number=payload.existing_ll_number,
        emergency_contact=payload.emergency_contact,
    )
    db.add(learner)
    db.commit()
    db.refresh(learner)
    return {"id": learner.id, "learner_code": learner.learner_code, "full_name": learner.full_name}


@router.get("/learners/{learner_id}")
def get_learner_history(
    learner_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    if role == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != learner_id:
            raise HTTPException(status_code=403, detail="You can only view your own profile.")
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
            raise HTTPException(status_code=403, detail="You can only view learners assigned to you.")

    l = db.query(Learner).filter(Learner.id == learner_id).first()
    if not l:
        raise HTTPException(status_code=404, detail="Learner not found.")

    courses = {c.id: c.name for c in db.query(Course).all()}
    enrollments = db.query(Enrollment).filter(Enrollment.learner_id == l.id).order_by(Enrollment.id.desc()).all()
    lessons = db.query(Lesson).filter(Lesson.learner_id == l.id).order_by(Lesson.scheduled_date.desc(), Lesson.start_time.desc()).all()
    progress = db.query(LessonProgress).filter(LessonProgress.learner_id == l.id).order_by(LessonProgress.lesson_number.desc()).all()
    docs = (
        []
        if role in ("instructor", "parent")
        else db.query(Document).filter(Document.learner_id == l.id).order_by(Document.id.desc()).all()
    )
    invoices = (
        []
        if role == "instructor"
        else db.query(Invoice).filter(Invoice.learner_id == l.id).order_by(Invoice.id.desc()).all()
    )
    lic = db.query(LicenceRecord).filter(LicenceRecord.learner_id == l.id).order_by(LicenceRecord.id.desc()).first()
    tests = db.query(TestResult).filter(TestResult.learner_id == l.id).order_by(TestResult.id.desc()).all()
    parents = db.query(Parent).filter(Parent.learner_id == l.id).all()

    return {
        "learner": {
            "id": l.id,
            "learner_code": l.learner_code,
            "full_name": l.full_name,
            "email": l.email,
            "phone": l.phone,
            "age": l.age,
            "gender": l.gender,
            "address": l.address,
            "pickup_address": l.pickup_address,
            "preferred_time_slot": l.preferred_time_slot,
            "vehicle_preference": l.vehicle_preference,
            "prefer_woman_instructor": l.prefer_woman_instructor,
            "has_existing_ll": l.has_existing_ll,
            "existing_ll_number": l.existing_ll_number,
            "has_permanent_dl": l.has_permanent_dl,
            "emergency_contact": l.emergency_contact,
        },
        "enrollments": [
            {
                "id": e.id,
                "enrollment_code": e.enrollment_code,
                "course_id": e.course_id,
                "course_name": courses.get(e.course_id),
                "enrolled_date": str(e.enrolled_date),
                "total_lessons": e.total_available_lessons,
                "completed_lessons": e.completed_lessons,
                "late_cancelled_lessons": e.late_cancelled_lessons,
                "remaining_lessons": e.remaining_lessons,
                "simulator_sessions_completed": e.simulator_sessions_completed,
                "status": e.status,
                "signed_at": e.signed_at.isoformat() if e.signed_at else None,
                "review_requested": e.review_requested,
                "review_rating": e.review_rating,
            }
            for e in enrollments
        ],
        "lessons": [
            {
                "id": ls.id,
                "lesson_number": ls.lesson_number,
                "scheduled_date": str(ls.scheduled_date),
                "start_time": ls.start_time.strftime("%H:%M"),
                "end_time": ls.end_time.strftime("%H:%M"),
                "status": ls.status,
                "lesson_type": ls.lesson_type,
                "instructor_id": ls.instructor_id,
                "vehicle_id": ls.vehicle_id,
            }
            for ls in lessons
        ],
        "progress": [
            {
                "id": p.id,
                "lesson_number": p.lesson_number,
                "recorded_date": str(p.recorded_date),
                "skills_practised": p.skills_practised,
                "steering_score": p.steering_score,
                "braking_score": p.braking_score,
                "parking_score": p.parking_score,
                "reversing_score": p.reversing_score,
                "hill_start_score": p.hill_start_score,
                "road_awareness_score": p.road_awareness_score,
                "overall_readiness": p.overall_readiness,
                "comments": p.comments,
            }
            for p in progress
        ],
        "documents": [
            {
                "id": d.id,
                "doc_type": d.doc_type,
                "original_filename": d.original_filename,
                "verification_status": d.verification_status,
                "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
            }
            for d in docs
        ],
        "invoices": [
            {
                "id": i.id,
                "invoice_number": i.invoice_number,
                "total_amount": float(i.total_amount),
                "paid_amount": float(i.paid_amount),
                "balance_due": float(i.balance_due),
                "status": i.status,
                "govt_fee_amount": float(i.govt_fee_amount),
            }
            for i in invoices
        ],
        "licence": (
            {
                "id": lic.id,
                "stage": lic.stage,
                "doc_verification_status": lic.doc_verification_status,
                "ll_number": lic.ll_number,
                "ll_issue_date": str(lic.ll_issue_date) if lic.ll_issue_date else None,
                "ll_expiry_date": str(lic.ll_expiry_date) if lic.ll_expiry_date else None,
                "dl_number": lic.dl_number,
            }
            if lic
            else None
        ),
        "mock_tests": [
            {
                "id": t.id,
                "score_percentage": t.score_percentage,
                "passed": t.passed,
                "taken_at": t.taken_at.isoformat() if t.taken_at else None,
            }
            for t in tests
        ],
        "parents": [
            {
                "id": p.id,
                "name": p.user.full_name if p.user else "",
                "email": p.user.email if p.user else "",
                "relationship_type": p.relationship_type,
                "consent_granted": p.consent_granted,
            }
            for p in parents
        ],
    }


@router.put("/learners/{learner_id}")
def update_learner(
    learner_id: int,
    payload: LearnerUpdate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    l = db.query(Learner).filter(Learner.id == learner_id).first()
    if not l:
        raise HTTPException(status_code=404, detail="Learner not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(l, field, val)
    db.commit()
    return {"id": l.id, "message": "Learner updated."}


@router.post("/learners/{learner_id}/documents", status_code=201)
async def upload_document(
    learner_id: int,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != learner_id:
            raise HTTPException(status_code=403, detail="Cannot upload documents for another learner.")
    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found.")

    orig_name = file.filename or "document.bin"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_DOC_EXTS:
        raise HTTPException(status_code=400, detail="Allowed formats: PDF, PNG, JPG, JPEG, WEBP.")

    safe_stored = f"{learner_id}_{doc_type}_{uuid.uuid4().hex}{ext}"
    dest = settings.upload_path / safe_stored
    content = await file.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 8 MB).")
    dest.write_bytes(content)

    doc = Document(
        learner_id=learner_id,
        doc_type=doc_type,
        original_filename=re.sub(r"[^a-zA-Z0-9._ -]", "_", orig_name),
        stored_filename=safe_stored,
        mime_type=file.content_type,
        verification_status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {
        "id": doc.id,
        "doc_type": doc.doc_type,
        "original_filename": doc.original_filename,
        "verification_status": doc.verification_status,
    }


@router.patch("/documents/{doc_id}/verify")
def verify_document(
    doc_id: int,
    status: str = Query(..., pattern="^(verified|rejected|pending)$"),
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc.verification_status = status
    doc.verified_by_id = current_user.id
    db.commit()
    return {"id": doc.id, "verification_status": doc.verification_status}


@router.get("/documents/{doc_id}/download")
def download_document(
    doc_id: int,
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != doc.learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    file_path = settings.upload_path / doc.stored_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found on server.")
    write_audit_log(
        db,
        action="document_downloaded",
        user_id=current_user.id,
        user_email=current_user.email,
        resource=f"document:{doc.id}",
        details=f"learner={doc.learner_id} type={doc.doc_type}",
    )
    return FileResponse(path=file_path, filename=doc.original_filename, media_type=doc.mime_type)


@router.post("/learners/{learner_id}/parents", status_code=201)
def link_parent(
    learner_id: int,
    payload: ParentLinkRequest,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found.")
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already in use.")
    role = db.query(Role).filter(Role.name == "parent").first()
    try:
        chosen_pw = (
            enforce_password_policy(payload.password, email=email, full_name=payload.full_name)
            if payload.password
            else generate_compliant_password()
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    u = User(
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        password_hash=hash_password(chosen_pw),
        is_active=True,
    )
    db.add(u)
    db.flush()
    p = Parent(
        user_id=u.id,
        learner_id=learner_id,
        relationship_type=payload.relationship_type,
        consent_granted=payload.consent_granted,
        consent_granted_at=datetime.now(timezone.utc) if payload.consent_granted else None,
    )
    db.add(p)
    db.commit()
    return {"parent_id": p.id, "email": email, "consent_granted": p.consent_granted}


@router.patch("/parents/{parent_id}/consent")
def toggle_parent_consent(
    parent_id: int,
    granted: bool = Query(...),
    current_user: User = Depends(require_roles("admin", "staff", "learner")),
    db: Session = Depends(get_db),
):
    p = db.query(Parent).filter(Parent.id == parent_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Parent link not found.")
    if get_role_name(current_user) == "learner":
        if not current_user.learner_profile or current_user.learner_profile.id != p.learner_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    p.consent_granted = granted
    p.consent_granted_at = datetime.now(timezone.utc) if granted else None
    db.commit()
    return {"parent_id": p.id, "consent_granted": p.consent_granted}
