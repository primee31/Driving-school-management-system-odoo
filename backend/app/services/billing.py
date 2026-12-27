from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy.orm import Session

from app.models.crm_courses import Course, Enrollment
from app.models.finance_platform import InstructorPayout, Invoice, Payment
from app.models.identity import Instructor, Learner
from app.models.scheduling import Lesson
from app.services.common import get_setting_bool, get_setting_decimal, notify_user


def _round2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_invoice_totals(
    db: Session,
    course_fee: Decimal,
    extra_lesson_fee: Decimal,
    licence_service_fee: Decimal,
    govt_fee_amount: Decimal,
    discount_amount: Decimal = Decimal("0.00"),
    apply_gst: Optional[bool] = None,
    gst_rate_override: Optional[Decimal] = None,
) -> dict:
    gst_on = get_setting_bool(db, "gst_enabled", True) if apply_gst is None else apply_gst
    gst_rate = get_setting_decimal(db, "gst_rate", "18") if gst_rate_override is None else gst_rate_override

    taxable = max(Decimal("0.00"), course_fee + extra_lesson_fee + licence_service_fee - discount_amount)
    gst_amount = _round2(taxable * gst_rate / Decimal("100")) if gst_on else Decimal("0.00")
    total = _round2(taxable + gst_amount + govt_fee_amount)

    return {
        "taxable_amount": _round2(taxable),
        "gst_applicable": gst_on,
        "gst_rate": _round2(gst_rate),
        "gst_amount": gst_amount,
        "govt_fee_amount": _round2(govt_fee_amount),
        "total_amount": total,
    }


def next_invoice_number(db: Session) -> str:
    last = db.query(Invoice).order_by(Invoice.id.desc()).first()
    seq = (last.id + 1) if last else 1
    return f"FG-{date.today().year}-{seq:04d}"


def create_enrollment_invoice(
    db: Session,
    learner: Learner,
    enrollment: Enrollment,
    course: Course,
    govt_fee_amount: Optional[Decimal] = None,
    discount_amount: Decimal = Decimal("0.00"),
    initial_payment: Decimal = Decimal("0.00"),
    payment_method: str = "upi",
    reference_no: Optional[str] = None,
    received_by_id: Optional[int] = None,
) -> Invoice:
    if govt_fee_amount is None:
        govt_fee_amount = (
            get_setting_decimal(db, "govt_ll_fee", "0") + get_setting_decimal(db, "govt_dl_fee", "0")
            if course.includes_licence_assistance
            else Decimal("0.00")
        )

    course_base = Decimal(str(course.fee)) - Decimal(str(course.licence_service_fee))
    if course_base < 0:
        course_base = Decimal(str(course.fee))
        lic_fee = Decimal("0.00")
    else:
        lic_fee = Decimal(str(course.licence_service_fee))

    totals = calculate_invoice_totals(
        db=db,
        course_fee=course_base,
        extra_lesson_fee=Decimal("0.00"),
        licence_service_fee=lic_fee,
        govt_fee_amount=govt_fee_amount,
        discount_amount=discount_amount,
    )

    inv = Invoice(
        invoice_number=next_invoice_number(db),
        learner_id=learner.id,
        enrollment_id=enrollment.id,
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=30),
        course_fee=_round2(course_base),
        extra_lesson_fee=Decimal("0.00"),
        licence_service_fee=_round2(lic_fee),
        discount_amount=_round2(discount_amount),
        taxable_amount=totals["taxable_amount"],
        gst_applicable=totals["gst_applicable"],
        gst_rate=totals["gst_rate"],
        gst_amount=totals["gst_amount"],
        govt_fee_amount=totals["govt_fee_amount"],
        total_amount=totals["total_amount"],
        paid_amount=Decimal("0.00"),
        status="unpaid",
        notes=f"Enrollment invoice for {course.name} ({enrollment.enrollment_code}). Govt RTO fees shown separately.",
    )
    db.add(inv)
    db.flush()

    if initial_payment > 0:
        record_payment(
            db=db,
            invoice=inv,
            amount=initial_payment,
            payment_method=payment_method,
            payment_date=date.today(),
            reference_no=reference_no,
            received_by_id=received_by_id,
            notes="Initial joining payment",
            auto_commit=False,
        )
    return inv


def record_payment(
    db: Session,
    invoice: Invoice,
    amount: Decimal,
    payment_method: str,
    payment_date: date,
    reference_no: Optional[str] = None,
    received_by_id: Optional[int] = None,
    notes: Optional[str] = None,
    auto_commit: bool = True,
) -> Payment:
    pmt = Payment(
        invoice_id=invoice.id,
        learner_id=invoice.learner_id,
        amount=_round2(amount),
        payment_method=payment_method,
        payment_date=payment_date,
        reference_no=reference_no,
        received_by_id=received_by_id,
        notes=notes,
    )
    db.add(pmt)
    invoice.paid_amount = _round2(Decimal(str(invoice.paid_amount)) + amount)
    if invoice.paid_amount >= Decimal(str(invoice.total_amount)):
        invoice.status = "paid"
    elif invoice.paid_amount > 0:
        invoice.status = "partial"
    else:
        invoice.status = "unpaid"

    learner = db.query(Learner).filter(Learner.id == invoice.learner_id).first()
    if learner and learner.user_id:
        notify_user(
            db,
            learner.user_id,
            "payment",
            "Payment Received",
            f"₹{_round2(amount)} received via {payment_method.upper()} for invoice {invoice.invoice_number}. Remaining balance: ₹{invoice.balance_due}.",
        )
    if auto_commit:
        db.commit()
        db.refresh(pmt)
    return pmt


def calculate_instructor_payout(
    db: Session,
    instructor: Instructor,
    period_start: date,
    period_end: date,
    save: bool = True,
) -> dict:
    lessons = (
        db.query(Lesson)
        .filter(
            Lesson.instructor_id == instructor.id,
            Lesson.status == "completed",
            Lesson.scheduled_date >= period_start,
            Lesson.scheduled_date <= period_end,
        )
        .all()
    )
    total_minutes = sum(l.duration_minutes for l in lessons)
    hours = _round2(Decimal(total_minutes) / Decimal("60"))
    rate = _round2(Decimal(str(instructor.hourly_rate)))
    total_amount = _round2(hours * rate)

    result = {
        "instructor_id": instructor.id,
        "instructor_name": instructor.user.full_name if instructor.user else instructor.employee_code,
        "period_start": str(period_start),
        "period_end": str(period_end),
        "lessons_count": len(lessons),
        "hours_taught": float(hours),
        "hourly_rate": float(rate),
        "total_amount": float(total_amount),
    }
    if save:
        existing = (
            db.query(InstructorPayout)
            .filter(
                InstructorPayout.instructor_id == instructor.id,
                InstructorPayout.period_start == period_start,
                InstructorPayout.period_end == period_end,
            )
            .first()
        )
        if existing:
            if existing.status != "paid":
                existing.lessons_count = len(lessons)
                existing.hours_taught = hours
                existing.hourly_rate = rate
                existing.total_amount = total_amount
                db.commit()
                db.refresh(existing)
            result["payout_id"] = existing.id
            result["status"] = existing.status
            result["updated_existing"] = True
        else:
            payout = InstructorPayout(
                instructor_id=instructor.id,
                period_start=period_start,
                period_end=period_end,
                lessons_count=len(lessons),
                hours_taught=hours,
                hourly_rate=rate,
                total_amount=total_amount,
                status="pending",
            )
            db.add(payout)
            db.commit()
            db.refresh(payout)
            result["payout_id"] = payout.id
            result["status"] = payout.status
    return result
