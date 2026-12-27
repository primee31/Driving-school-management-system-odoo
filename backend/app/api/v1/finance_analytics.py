import csv
import io
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    check_parent_consent_for_learner,
    get_current_user,
    get_role_name,
    require_roles,
)
from app.models.crm_courses import Course, Enrollment, Enquiry
from app.models.finance_platform import (
    Expense,
    InstructorPayout,
    Invoice,
    Notification,
    Payment,
)
from app.models.identity import Instructor, Learner, User
from app.models.licence_fleet import FuelExpense, RTOTest, TrafficFine, Vehicle, VehicleMaintenance
from app.models.scheduling import Lesson
from app.services.billing import (
    calculate_instructor_payout,
    calculate_invoice_totals,
    next_invoice_number,
    record_payment,
)
from app.services.common import get_setting, notify_user

router = APIRouter(tags=["Finance, Notifications & Analytics"])


class InvoiceCreate(BaseModel):
    learner_id: int
    enrollment_id: Optional[int] = None
    course_fee: Decimal = Decimal("0.00")
    extra_lesson_fee: Decimal = Decimal("0.00")
    licence_service_fee: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    govt_fee_amount: Decimal = Decimal("0.00")
    apply_gst: Optional[bool] = None
    notes: Optional[str] = None


class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_method: str = Field(..., pattern="^(cash|card|upi)$")
    payment_date: Optional[date] = None
    reference_no: Optional[str] = None
    notes: Optional[str] = None


class ExpenseCreate(BaseModel):
    category: str = Field(..., pattern="^(insurance|rent|utilities|salary|marketing|equipment|other)$")
    description: str = Field(..., min_length=3, max_length=255)
    amount: Decimal = Field(..., gt=0)
    expense_date: Optional[date] = None
    vendor: Optional[str] = None
    payment_method: str = Field("upi", pattern="^(cash|card|upi|bank)$")


class RefundRequest(BaseModel):
    amount: Optional[Decimal] = None
    reason: str = "Refund issued"


class PayoutCalculateRequest(BaseModel):
    period_start: date
    period_end: date
    instructor_id: Optional[int] = None
    save: bool = True


# ------------------------------------------------------------------ Finance

@router.get("/finance/invoices")
def list_invoices(
    status: Optional[str] = None,
    learner_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = get_role_name(current_user)
    q = db.query(Invoice)
    if role == "instructor":
        raise HTTPException(status_code=403, detail="Instructors cannot access learner invoices.")
    if role == "learner" and current_user.learner_profile:
        q = q.filter(Invoice.learner_id == current_user.learner_profile.id)
    elif role == "parent":
        if not current_user.parent_profile:
            return []
        check_parent_consent_for_learner(db, current_user, current_user.parent_profile.learner_id)
        q = q.filter(Invoice.learner_id == current_user.parent_profile.learner_id)
    elif learner_id:
        q = q.filter(Invoice.learner_id == learner_id)

    if status:
        q = q.filter(Invoice.status == status)

    learners = {l.id: l.full_name for l in db.query(Learner).all()}
    rows = q.order_by(Invoice.id.desc()).all()
    return [
        {
            "id": i.id,
            "invoice_number": i.invoice_number,
            "learner_id": i.learner_id,
            "learner_name": learners.get(i.learner_id, ""),
            "enrollment_id": i.enrollment_id,
            "issue_date": str(i.issue_date),
            "due_date": str(i.due_date) if i.due_date else None,
            "course_fee": float(i.course_fee),
            "extra_lesson_fee": float(i.extra_lesson_fee),
            "licence_service_fee": float(i.licence_service_fee),
            "discount_amount": float(i.discount_amount),
            "taxable_amount": float(i.taxable_amount),
            "gst_applicable": i.gst_applicable,
            "gst_rate": float(i.gst_rate),
            "gst_amount": float(i.gst_amount),
            "govt_fee_amount": float(i.govt_fee_amount),
            "total_amount": float(i.total_amount),
            "paid_amount": float(i.paid_amount),
            "balance_due": float(i.balance_due),
            "status": i.status,
            "notes": i.notes,
        }
        for i in rows
    ]


@router.post("/finance/invoices", status_code=201)
def create_invoice(
    payload: InvoiceCreate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    totals = calculate_invoice_totals(
        db=db,
        course_fee=payload.course_fee,
        extra_lesson_fee=payload.extra_lesson_fee,
        licence_service_fee=payload.licence_service_fee,
        govt_fee_amount=payload.govt_fee_amount,
        discount_amount=payload.discount_amount,
        apply_gst=payload.apply_gst,
    )
    inv = Invoice(
        invoice_number=next_invoice_number(db),
        learner_id=payload.learner_id,
        enrollment_id=payload.enrollment_id,
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=30),
        course_fee=payload.course_fee,
        extra_lesson_fee=payload.extra_lesson_fee,
        licence_service_fee=payload.licence_service_fee,
        discount_amount=payload.discount_amount,
        taxable_amount=totals["taxable_amount"],
        gst_applicable=totals["gst_applicable"],
        gst_rate=totals["gst_rate"],
        gst_amount=totals["gst_amount"],
        govt_fee_amount=totals["govt_fee_amount"],
        total_amount=totals["total_amount"],
        paid_amount=Decimal("0.00"),
        status="unpaid",
        notes=payload.notes,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return {"id": inv.id, "invoice_number": inv.invoice_number, "total_amount": float(inv.total_amount)}


@router.get("/finance/invoices/{invoice_id}/print")
def get_printable_invoice(
    invoice_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    role = get_role_name(current_user)
    if role == "instructor":
        raise HTTPException(status_code=403, detail="Instructors cannot access learner invoices.")
    if role == "learner" and (not current_user.learner_profile or current_user.learner_profile.id != inv.learner_id):
        raise HTTPException(status_code=403, detail="Access denied.")
    if role == "parent":
        check_parent_consent_for_learner(db, current_user, inv.learner_id)

    learner = db.query(Learner).filter(Learner.id == inv.learner_id).first()
    payments = db.query(Payment).filter(Payment.invoice_id == inv.id).order_by(Payment.payment_date).all()
    return {
        "school": {
            "name": get_setting(db, "school_name", "FirstGear Driving School"),
            "address": get_setting(db, "school_address", "Pune, Maharashtra"),
            "phone": get_setting(db, "school_phone", ""),
            "gstin": get_setting(db, "school_gstin", ""),
        },
        "learner": {
            "name": learner.full_name if learner else "",
            "phone": learner.phone if learner else "",
            "email": learner.email if learner else "",
            "address": learner.address if learner else "",
        },
        "invoice": {
            "invoice_number": inv.invoice_number,
            "issue_date": str(inv.issue_date),
            "due_date": str(inv.due_date) if inv.due_date else None,
            "course_fee": float(inv.course_fee),
            "extra_lesson_fee": float(inv.extra_lesson_fee),
            "licence_service_fee": float(inv.licence_service_fee),
            "discount_amount": float(inv.discount_amount),
            "taxable_amount": float(inv.taxable_amount),
            "gst_applicable": inv.gst_applicable,
            "gst_rate": float(inv.gst_rate),
            "gst_amount": float(inv.gst_amount),
            "govt_fee_amount": float(inv.govt_fee_amount),
            "total_amount": float(inv.total_amount),
            "paid_amount": float(inv.paid_amount),
            "balance_due": float(inv.balance_due),
            "status": inv.status,
            "notes": inv.notes,
        },
        "payments": [
            {
                "id": p.id,
                "amount": float(p.amount),
                "method": p.payment_method,
                "payment_date": str(p.payment_date),
                "reference_no": p.reference_no,
            }
            for p in payments
        ],
    }


@router.post("/finance/invoices/{invoice_id}/payments", status_code=201)
def add_payment(
    invoice_id: int,
    payload: PaymentCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    if payload.amount > inv.balance_due + Decimal("0.01"):
        raise HTTPException(
            status_code=400,
            detail=f"Payment exceeds remaining balance due (₹{inv.balance_due}).",
        )
    pmt = record_payment(
        db=db,
        invoice=inv,
        amount=payload.amount,
        payment_method=payload.payment_method,
        payment_date=payload.payment_date or date.today(),
        reference_no=payload.reference_no,
        received_by_id=current_user.id,
        notes=payload.notes,
    )
    return {
        "payment_id": pmt.id,
        "invoice_status": inv.status,
        "paid_amount": float(inv.paid_amount),
        "balance_due": float(inv.balance_due),
    }


@router.get("/finance/payments")
def list_payments(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    learners = {l.id: l.full_name for l in db.query(Learner).all()}
    invs = {i.id: i.invoice_number for i in db.query(Invoice).all()}
    return [
        {
            "id": p.id,
            "invoice_number": invs.get(p.invoice_id, ""),
            "learner_name": learners.get(p.learner_id, ""),
            "amount": float(p.amount),
            "payment_method": p.payment_method,
            "payment_date": str(p.payment_date),
            "reference_no": p.reference_no,
            "notes": p.notes,
        }
        for p in db.query(Payment).order_by(Payment.payment_date.desc(), Payment.id.desc()).limit(200).all()
    ]


@router.post("/finance/payments/{payment_id}/refund", status_code=201)
def refund_payment(
    payment_id: int,
    payload: RefundRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pmt = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pmt:
        raise HTTPException(status_code=404, detail="Payment not found.")
    if pmt.amount <= 0:
        raise HTTPException(status_code=400, detail="Cannot refund a refund entry.")
    refund_amt = payload.amount if payload.amount is not None else pmt.amount
    if refund_amt <= 0 or refund_amt > pmt.amount:
        raise HTTPException(status_code=400, detail=f"Refund amount must be between ₹0.01 and ₹{pmt.amount}.")
    inv = db.query(Invoice).filter(Invoice.id == pmt.invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    ref = Payment(
        invoice_id=inv.id,
        learner_id=inv.learner_id,
        amount=-Decimal(str(refund_amt)).quantize(Decimal("0.01")),
        payment_method=pmt.payment_method,
        payment_date=date.today(),
        reference_no=f"REF-{pmt.id}",
        received_by_id=current_user.id,
        notes=payload.reason,
    )
    db.add(ref)
    inv.paid_amount = max(Decimal("0.00"), Decimal(str(inv.paid_amount)) - Decimal(str(refund_amt)))
    inv.status = "paid" if inv.paid_amount >= Decimal(str(inv.total_amount)) else ("partial" if inv.paid_amount > 0 else "unpaid")
    db.commit()
    db.refresh(ref)
    return {
        "refund_payment_id": ref.id,
        "refunded_amount": float(refund_amt),
        "invoice_status": inv.status,
        "paid_amount": float(inv.paid_amount),
        "balance_due": float(inv.balance_due),
    }


@router.get("/finance/expenses")
def list_expenses(
    category: Optional[str] = None,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(Expense)
    if category:
        q = q.filter(Expense.category == category)
    rows = q.order_by(Expense.expense_date.desc(), Expense.id.desc()).all()
    return [
        {
            "id": e.id,
            "category": e.category,
            "description": e.description,
            "amount": float(e.amount),
            "expense_date": str(e.expense_date),
            "vendor": e.vendor,
            "payment_method": e.payment_method,
        }
        for e in rows
    ]


@router.post("/finance/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    e = Expense(
        category=payload.category,
        description=payload.description.strip(),
        amount=payload.amount,
        expense_date=payload.expense_date or date.today(),
        vendor=payload.vendor,
        payment_method=payload.payment_method,
        recorded_by_id=current_user.id,
    )
    db.add(e)
    db.commit()
    db.refresh(e)
    return {"id": e.id, "amount": float(e.amount)}


@router.delete("/finance/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    e = db.query(Expense).filter(Expense.id == expense_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Expense not found.")
    db.delete(e)
    db.commit()
    return {"deleted": True}


@router.post("/finance/dues/remind")
def send_due_reminders(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    pending = db.query(Invoice).filter(Invoice.status.in_(["unpaid", "partial"])).all()
    sent = 0
    for inv in pending:
        learner = db.query(Learner).filter(Learner.id == inv.learner_id).first()
        if learner and learner.user_id:
            notify_user(
                db,
                learner.user_id,
                "payment",
                "Payment Reminder",
                f"Friendly reminder: ₹{inv.balance_due} is due on invoice {inv.invoice_number}. Pay via Cash, Card, or UPI at FirstGear.",
            )
            sent += 1
    db.commit()
    return {"reminders_sent": sent}


@router.get("/finance/payouts")
def list_payouts(
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(InstructorPayout)
    if get_role_name(current_user) == "instructor" and current_user.instructor_profile:
        q = q.filter(InstructorPayout.instructor_id == current_user.instructor_profile.id)
    insts = {i.id: (i.user.full_name if i.user else i.employee_code) for i in db.query(Instructor).all()}
    return [
        {
            "id": p.id,
            "instructor_id": p.instructor_id,
            "instructor_name": insts.get(p.instructor_id, ""),
            "period_start": str(p.period_start),
            "period_end": str(p.period_end),
            "lessons_count": p.lessons_count,
            "hours_taught": float(p.hours_taught),
            "hourly_rate": float(p.hourly_rate),
            "total_amount": float(p.total_amount),
            "status": p.status,
            "paid_date": str(p.paid_date) if p.paid_date else None,
        }
        for p in q.order_by(InstructorPayout.id.desc()).all()
    ]


@router.post("/finance/payouts/calculate")
def calc_payouts(
    payload: PayoutCalculateRequest,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    insts = (
        db.query(Instructor).filter(Instructor.id == payload.instructor_id).all()
        if payload.instructor_id
        else db.query(Instructor).all()
    )
    results = [
        calculate_instructor_payout(db, inst, payload.period_start, payload.period_end, save=payload.save)
        for inst in insts
    ]
    return {"payouts": results}


@router.patch("/finance/payouts/{payout_id}/mark-paid")
def mark_payout_paid(
    payout_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    p = db.query(InstructorPayout).filter(InstructorPayout.id == payout_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Payout not found.")
    p.status = "paid"
    p.paid_date = date.today()
    db.commit()
    return {"id": p.id, "status": p.status, "paid_date": str(p.paid_date)}


# ------------------------------------------------------------------ Notifications

@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.id.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": n.id,
            "notif_type": n.notif_type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in rows
    ]


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).update({"is_read": True})
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ Admin Analytics

@router.get("/analytics/dashboard")
def get_admin_dashboard(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    today = date.today()
    week_ago = today - timedelta(days=6)
    month_start = today.replace(day=1)

    total_learners = db.query(Learner).count()
    new_enquiries = db.query(Enquiry).filter(Enquiry.status.in_(["new", "contacted", "trial_scheduled"])).count()
    total_enquiries = db.query(Enquiry).count()
    converted_enquiries = db.query(Enquiry).filter(Enquiry.status == "converted").count()
    conversion_rate = round((converted_enquiries / total_enquiries) * 100, 1) if total_enquiries else 0.0

    active_learners = db.query(Enrollment).filter(Enrollment.status == "active").count()
    completed_courses = db.query(Enrollment).filter(Enrollment.status == "completed").count()
    total_instructors = db.query(Instructor).count()
    available_vehicles = db.query(Vehicle).filter(Vehicle.status.in_(["available", "in_use"])).count()
    total_vehicles = db.query(Vehicle).count()
    todays_lessons = db.query(Lesson).filter(Lesson.scheduled_date == today, Lesson.status == "scheduled").count()

    all_payments = db.query(Payment).all()
    revenue_today = sum(float(p.amount) for p in all_payments if p.payment_date == today)
    revenue_week = sum(float(p.amount) for p in all_payments if week_ago <= p.payment_date <= today)
    revenue_month = sum(float(p.amount) for p in all_payments if p.payment_date >= month_start)
    if start_date and end_date:
        revenue_filtered = sum(float(p.amount) for p in all_payments if start_date <= p.payment_date <= end_date)
    else:
        revenue_filtered = revenue_month

    invoices = db.query(Invoice).all()
    outstanding_payments = sum(float(i.balance_due) for i in invoices if i.status in ("unpaid", "partial"))

    # Revenue by course
    courses = {c.id: c.name for c in db.query(Course).all()}
    enr_course = {e.id: e.course_id for e in db.query(Enrollment).all()}
    rev_by_course: dict[str, float] = {name: 0.0 for name in courses.values()}
    for i in invoices:
        if i.enrollment_id and i.enrollment_id in enr_course:
            cname = courses.get(enr_course[i.enrollment_id], "Other")
            rev_by_course[cname] = round(rev_by_course.get(cname, 0.0) + float(i.paid_amount), 2)

    # 7-day revenue trend
    daily_trend = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        amt = sum(float(p.amount) for p in all_payments if p.payment_date == d)
        daily_trend.append({"date": d.strftime("%d %b"), "revenue": round(amt, 2)})

    # Payment method breakdown
    method_totals = {"upi": 0.0, "card": 0.0, "cash": 0.0}
    for p in all_payments:
        method_totals[p.payment_method] = round(method_totals.get(p.payment_method, 0.0) + float(p.amount), 2)

    # Fleet running expenses & operational expenses
    fuel_total = sum(float(f.cost) for f in db.query(FuelExpense).all())
    maint_total = sum(float(m.cost) for m in db.query(VehicleMaintenance).all())
    fines_total = sum(float(tf.amount) for tf in db.query(TrafficFine).all())
    ops_total = sum(float(e.amount) for e in db.query(Expense).all())
    total_collected = sum(float(p.amount) for p in all_payments)
    total_expenses_all = fuel_total + maint_total + fines_total + ops_total
    net_revenue = total_collected - total_expenses_all

    top_vehicles = []
    for v in db.query(Vehicle).all():
        fc = sum(float(f.cost) for f in db.query(FuelExpense).filter(FuelExpense.vehicle_id == v.id).all())
        mc = sum(float(m.cost) for m in db.query(VehicleMaintenance).filter(VehicleMaintenance.vehicle_id == v.id).all())
        tfc = sum(float(tf.amount) for tf in db.query(TrafficFine).filter(TrafficFine.vehicle_id == v.id).all())
        top_vehicles.append(
            {
                "vehicle_code": v.vehicle_code,
                "make_model": v.make_model,
                "breakdown_count": v.breakdown_count,
                "running_cost": round(fc + mc + tfc, 2),
                "status": v.status,
            }
        )
    top_vehicles.sort(key=lambda x: (x["breakdown_count"], x["running_cost"]), reverse=True)

    # First-attempt pass rate
    first_attempts = db.query(RTOTest).filter(RTOTest.attempt_number == 1, RTOTest.result.in_(["passed", "failed"])).all()
    passed_first = sum(1 for t in first_attempts if t.result == "passed")
    first_attempt_pass_rate = round((passed_first / len(first_attempts)) * 100, 1) if first_attempts else 0.0

    # Instructor performance
    inst_perf = []
    for inst in db.query(Instructor).all():
        completed = db.query(Lesson).filter(Lesson.instructor_id == inst.id, Lesson.status == "completed").all()
        hours = round(sum(l.duration_minutes for l in completed) / 60.0, 1)
        inst_perf.append(
            {
                "instructor_id": inst.id,
                "name": inst.user.full_name if inst.user else inst.employee_code,
                "shift": inst.shift_type,
                "completed_lessons": len(completed),
                "hours_taught": hours,
            }
        )
    inst_perf.sort(key=lambda x: x["completed_lessons"], reverse=True)

    return {
        "kpis": {
            "total_learners": total_learners,
            "new_enquiries": new_enquiries,
            "active_learners": active_learners,
            "completed_courses": completed_courses,
            "total_instructors": total_instructors,
            "available_vehicles": available_vehicles,
            "total_vehicles": total_vehicles,
            "todays_lessons": todays_lessons,
            "revenue_today": round(revenue_today, 2),
            "revenue_week": round(revenue_week, 2),
            "revenue_month": round(revenue_month, 2),
            "revenue_filtered": round(revenue_filtered, 2),
            "outstanding_payments": round(outstanding_payments, 2),
            "total_vehicle_expenses": round(fuel_total + maint_total + fines_total, 2),
            "fuel_expenses": round(fuel_total, 2),
            "maintenance_expenses": round(maint_total, 2),
            "traffic_fines": round(fines_total, 2),
            "operational_expenses": round(ops_total, 2),
            "total_expenses": round(total_expenses_all, 2),
            "net_revenue": round(net_revenue, 2),
            "first_attempt_pass_rate": first_attempt_pass_rate,
            "enquiry_conversion_rate": conversion_rate,
        },
        "revenue_by_course": [{"course": k, "revenue": v} for k, v in rev_by_course.items()],
        "daily_revenue_trend": daily_trend,
        "payment_methods": [{"method": k.upper(), "amount": v} for k, v in method_totals.items()],
        "instructor_performance": inst_perf[:10],
        "vehicle_cost_and_breakdowns": top_vehicles[:8],
    }


@router.get("/analytics/export/csv")
def export_monthly_report_csv(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    data = get_admin_dashboard(db=db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["FirstGear Driving School - Summary Report", str(date.today())])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    for k, v in data["kpis"].items():
        writer.writerow([k.replace("_", " ").title(), v])
    writer.writerow([])
    writer.writerow(["Course", "Revenue (INR)"])
    for row in data["revenue_by_course"]:
        writer.writerow([row["course"], row["revenue"]])
    writer.writerow([])
    writer.writerow(["Instructor", "Shift", "Completed Lessons", "Hours Taught"])
    for row in data["instructor_performance"]:
        writer.writerow([row["name"], row["shift"], row["completed_lessons"], row["hours_taught"]])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=firstgear_report_{date.today()}.csv"},
    )
