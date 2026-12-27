from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.identity import Instructor, User
from app.models.licence_fleet import FuelExpense, TrafficFine, Vehicle, VehicleMaintenance
from app.models.scheduling import Lesson
from app.services.fleet import (
    reassign_lesson_vehicle,
    report_vehicle_breakdown,
    trace_traffic_fine_driver,
)

router = APIRouter(tags=["Fleet & Maintenance"])


class VehicleCreate(BaseModel):
    vehicle_code: str
    registration_no: str
    vehicle_type: str = "car"
    make_model: str
    year: int = 2024
    dual_control: bool = True
    fuel_type: str = "petrol"
    odometer_km: int = 0
    insurance_expiry: Optional[date] = None
    puc_expiry: Optional[date] = None
    fitness_expiry: Optional[date] = None
    next_service_due: Optional[date] = None
    assigned_instructor_id: Optional[int] = None


class BreakdownRequest(BaseModel):
    description: str = Field(..., min_length=4)
    estimated_cost: float = 0.0


class ReassignVehicleRequest(BaseModel):
    new_vehicle_id: int


class MaintenanceCreate(BaseModel):
    vehicle_id: int
    record_type: str = "service"  # service/repair/inspection
    description: str
    service_date: date
    cost: Decimal = Decimal("0.00")
    odometer_km: Optional[int] = None
    vendor: Optional[str] = None
    mark_vehicle_available: bool = False


class FuelCreate(BaseModel):
    vehicle_id: int
    fill_date: date
    liters: Decimal
    cost: Decimal
    odometer_km: Optional[int] = None
    station: Optional[str] = None


class FineCreate(BaseModel):
    vehicle_id: int
    violation_date: date
    incident_clock: Optional[str] = None  # HH:MM
    violation_type: str
    challan_number: Optional[str] = None
    amount: Decimal
    notes: Optional[str] = None


@router.get("/fleet/vehicles")
def list_vehicles(
    vehicle_type: Optional[str] = None,
    status: Optional[str] = None,
    _: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(Vehicle)
    if vehicle_type:
        q = q.filter(Vehicle.vehicle_type == vehicle_type)
    if status:
        q = q.filter(Vehicle.status == status)

    today = date.today()
    soon = today + timedelta(days=30)
    instructors = {i.id: (i.user.full_name if i.user else i.employee_code) for i in db.query(Instructor).all()}

    out = []
    for v in q.order_by(Vehicle.vehicle_code).all():
        fuel_total = sum(float(f.cost) for f in db.query(FuelExpense).filter(FuelExpense.vehicle_id == v.id).all())
        maint_total = sum(float(m.cost) for m in db.query(VehicleMaintenance).filter(VehicleMaintenance.vehicle_id == v.id).all())
        fine_total = sum(float(tf.amount) for tf in db.query(TrafficFine).filter(TrafficFine.vehicle_id == v.id).all())

        alerts = []
        if v.insurance_expiry and v.insurance_expiry <= soon:
            alerts.append(f"Insurance due {v.insurance_expiry}")
        if v.puc_expiry and v.puc_expiry <= soon:
            alerts.append(f"PUC due {v.puc_expiry}")
        if v.fitness_expiry and v.fitness_expiry <= soon:
            alerts.append(f"Fitness due {v.fitness_expiry}")
        if v.next_service_due and v.next_service_due <= soon:
            alerts.append(f"Service due {v.next_service_due}")

        out.append(
            {
                "id": v.id,
                "vehicle_code": v.vehicle_code,
                "registration_no": v.registration_no,
                "vehicle_type": v.vehicle_type,
                "make_model": v.make_model,
                "year": v.year,
                "dual_control": v.dual_control,
                "fuel_type": v.fuel_type,
                "odometer_km": v.odometer_km,
                "insurance_expiry": str(v.insurance_expiry) if v.insurance_expiry else None,
                "puc_expiry": str(v.puc_expiry) if v.puc_expiry else None,
                "fitness_expiry": str(v.fitness_expiry) if v.fitness_expiry else None,
                "last_service_date": str(v.last_service_date) if v.last_service_date else None,
                "next_service_due": str(v.next_service_due) if v.next_service_due else None,
                "status": v.status,
                "breakdown_count": v.breakdown_count,
                "assigned_instructor_id": v.assigned_instructor_id,
                "assigned_instructor_name": instructors.get(v.assigned_instructor_id),
                "fuel_cost": round(fuel_total, 2),
                "maintenance_cost": round(maint_total, 2),
                "fines_cost": round(fine_total, 2),
                "total_running_cost": round(fuel_total + maint_total + fine_total, 2),
                "alerts": alerts,
            }
        )
    return out


@router.post("/fleet/vehicles", status_code=201)
def create_vehicle(
    payload: VehicleCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    v = Vehicle(**payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return {"id": v.id, "vehicle_code": v.vehicle_code}


@router.patch("/fleet/vehicles/{vehicle_id}/status")
def set_vehicle_status(
    vehicle_id: int,
    status: str,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    if status not in ("available", "in_use", "maintenance", "breakdown"):
        raise HTTPException(status_code=400, detail="Invalid vehicle status.")
    v = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    v.status = status
    db.commit()
    return {"id": v.id, "status": v.status}


@router.post("/fleet/vehicles/{vehicle_id}/breakdown")
def report_breakdown(
    vehicle_id: int,
    payload: BreakdownRequest,
    current_user: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    v = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    return report_vehicle_breakdown(
        db=db,
        vehicle=v,
        description=payload.description,
        reported_by_id=current_user.id,
        estimated_cost=payload.estimated_cost,
    )


@router.post("/fleet/lessons/{lesson_id}/reassign-vehicle")
def reassign_vehicle_route(
    lesson_id: int,
    payload: ReassignVehicleRequest,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    lsn = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lsn:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    return reassign_lesson_vehicle(db, lsn, payload.new_vehicle_id)


@router.get("/fleet/maintenance")
def list_maintenance(
    vehicle_id: Optional[int] = None,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(VehicleMaintenance)
    if vehicle_id:
        q = q.filter(VehicleMaintenance.vehicle_id == vehicle_id)
    vehs = {v.id: v.vehicle_code for v in db.query(Vehicle).all()}
    return [
        {
            "id": m.id,
            "vehicle_id": m.vehicle_id,
            "vehicle_code": vehs.get(m.vehicle_id, ""),
            "record_type": m.record_type,
            "description": m.description,
            "service_date": str(m.service_date),
            "cost": float(m.cost),
            "odometer_km": m.odometer_km,
            "vendor": m.vendor,
            "status": m.status,
        }
        for m in q.order_by(VehicleMaintenance.service_date.desc(), VehicleMaintenance.id.desc()).all()
    ]


@router.post("/fleet/maintenance", status_code=201)
def add_maintenance(
    payload: MaintenanceCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    v = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    m = VehicleMaintenance(
        vehicle_id=payload.vehicle_id,
        record_type=payload.record_type,
        description=payload.description,
        service_date=payload.service_date,
        cost=payload.cost,
        odometer_km=payload.odometer_km,
        vendor=payload.vendor,
        status="completed",
        reported_by_id=current_user.id,
    )
    db.add(m)
    if payload.record_type == "service":
        v.last_service_date = payload.service_date
        v.next_service_due = payload.service_date + timedelta(days=90)
    if payload.mark_vehicle_available:
        v.status = "available"
    db.commit()
    return {"id": m.id}


@router.get("/fleet/fuel")
def list_fuel(
    vehicle_id: Optional[int] = None,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(FuelExpense)
    if vehicle_id:
        q = q.filter(FuelExpense.vehicle_id == vehicle_id)
    vehs = {v.id: v.vehicle_code for v in db.query(Vehicle).all()}
    return [
        {
            "id": f.id,
            "vehicle_id": f.vehicle_id,
            "vehicle_code": vehs.get(f.vehicle_id, ""),
            "fill_date": str(f.fill_date),
            "liters": float(f.liters),
            "cost": float(f.cost),
            "odometer_km": f.odometer_km,
            "station": f.station,
        }
        for f in q.order_by(FuelExpense.fill_date.desc(), FuelExpense.id.desc()).all()
    ]


@router.post("/fleet/fuel", status_code=201)
def add_fuel(
    payload: FuelCreate,
    current_user: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    f = FuelExpense(**payload.model_dump(), recorded_by_id=current_user.id)
    db.add(f)
    if payload.odometer_km:
        v = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
        if v and payload.odometer_km > (v.odometer_km or 0):
            v.odometer_km = payload.odometer_km
    db.commit()
    return {"id": f.id}


@router.get("/fleet/fines")
def list_fines(
    vehicle_id: Optional[int] = None,
    _: User = Depends(require_roles("admin", "staff", "instructor")),
    db: Session = Depends(get_db),
):
    q = db.query(TrafficFine)
    if vehicle_id:
        q = q.filter(TrafficFine.vehicle_id == vehicle_id)
    vehs = {v.id: v.vehicle_code for v in db.query(Vehicle).all()}
    insts = {i.id: (i.user.full_name if i.user else i.employee_code) for i in db.query(Instructor).all()}
    return [
        {
            "id": tf.id,
            "vehicle_id": tf.vehicle_id,
            "vehicle_code": vehs.get(tf.vehicle_id, ""),
            "instructor_id": tf.instructor_id,
            "instructor_name": insts.get(tf.instructor_id, "Untraced"),
            "lesson_id": tf.lesson_id,
            "violation_date": str(tf.violation_date),
            "incident_clock": tf.incident_clock,
            "violation_type": tf.violation_type,
            "challan_number": tf.challan_number,
            "amount": float(tf.amount),
            "status": tf.status,
            "notes": tf.notes,
        }
        for tf in q.order_by(TrafficFine.violation_date.desc(), TrafficFine.id.desc()).all()
    ]


@router.post("/fleet/fines", status_code=201)
def record_fine(
    payload: FineCreate,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    inst_id, lesson_id = trace_traffic_fine_driver(
        db=db,
        vehicle_id=payload.vehicle_id,
        violation_date=payload.violation_date,
        incident_clock=payload.incident_clock,
    )
    tf = TrafficFine(
        vehicle_id=payload.vehicle_id,
        instructor_id=inst_id,
        lesson_id=lesson_id,
        violation_date=payload.violation_date,
        incident_clock=payload.incident_clock,
        violation_type=payload.violation_type,
        challan_number=payload.challan_number,
        amount=payload.amount,
        notes=payload.notes,
        status="unpaid",
    )
    db.add(tf)
    db.commit()
    db.refresh(tf)
    traced_name = None
    if inst_id:
        inst = db.query(Instructor).filter(Instructor.id == inst_id).first()
        traced_name = inst.user.full_name if inst and inst.user else None
    return {
        "id": tf.id,
        "traced_instructor_id": inst_id,
        "traced_instructor_name": traced_name,
        "traced_lesson_id": lesson_id,
    }


@router.patch("/fleet/fines/{fine_id}/status")
def update_fine_status(
    fine_id: int,
    status: str,
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    if status not in ("unpaid", "paid", "disputed", "waived"):
        raise HTTPException(status_code=400, detail="Invalid fine status.")
    tf = db.query(TrafficFine).filter(TrafficFine.id == fine_id).first()
    if not tf:
        raise HTTPException(status_code=404, detail="Traffic fine not found.")
    tf.status = status
    db.commit()
    return {"id": tf.id, "status": tf.status}
