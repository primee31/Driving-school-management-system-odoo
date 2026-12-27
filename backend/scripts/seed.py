"""Seed script for FirstGear Driving School (Pune) realistic hackathon demo data.

Run from backend/ directory:
    .venv\\Scripts\\python.exe -m scripts.seed
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.services.passwords import enforce_password_policy
from app.models import (
    Course,
    Document,
    Enrollment,
    Enquiry,
    Expense,
    FuelExpense,
    Instructor,
    InstructorLeave,
    InstructorPayout,
    Invoice,
    Learner,
    Lesson,
    LessonBooking,
    LessonProgress,
    LicenceRecord,
    MockTest,
    Notification,
    Parent,
    Payment,
    Question,
    Role,
    RTOTest,
    TestResult,
    TrafficFine,
    User,
    Vehicle,
    VehicleMaintenance,
)
from app.services.common import ensure_default_settings


def get_seed_passwords() -> dict[str, str]:
    """Return strong, policy-compliant seed passwords (overridable via env vars)."""
    return {
        "admin": os.getenv("SEED_ADMIN_PASSWORD", "Apex#Route92!Qx"),
        "staff": os.getenv("SEED_STAFF_PASSWORD", "Desk#Shift47!Km"),
        "instructor": os.getenv("SEED_INSTRUCTOR_PASSWORD", "Clutch#Road58!Zp"),
        "learner": os.getenv("SEED_LEARNER_PASSWORD", "Wheel#Lane63!Tr"),
        "parent": os.getenv("SEED_PARENT_PASSWORD", "Guard#View74!Hn"),
    }


def _checked_hash(password: str, email: str, full_name: str) -> str:
    enforce_password_policy(password=password, email=email, full_name=full_name)
    return hash_password(password)


def seed_all():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_default_settings(db)
        if db.query(User).count() > 0:
            print("Database already seeded. Skipping duplicate inserts.")
            return

        today = date.today()
        pw_map = get_seed_passwords()

        # 1. Roles
        role_map = {}
        for rname, desc in [
            ("admin", "Owner / Administrator with full access"),
            ("staff", "Office staff handling enquiries, admissions, billing & RTO"),
            ("instructor", "Driving instructor managing schedule and learner progress"),
            ("learner", "Enrolled student"),
            ("parent", "Linked parent/guardian with consent-gated read-only view"),
        ]:
            r = Role(name=rname, description=desc)
            db.add(r)
            db.flush()
            role_map[rname] = r

        # 2. Admin & Staff
        admin_u = User(
            role_id=role_map["admin"].id,
            full_name="Vikram Deshmukh",
            email="admin@firstgear.in",
            phone="9822001001",
            password_hash=_checked_hash(pw_map["admin"], "admin@firstgear.in", "Vikram Deshmukh"),
        )
        staff_u1 = User(
            role_id=role_map["staff"].id,
            full_name="Snehal Joshi",
            email="staff@firstgear.in",
            phone="9822001002",
            password_hash=_checked_hash(pw_map["staff"], "staff@firstgear.in", "Snehal Joshi"),
        )
        staff_u2 = User(
            role_id=role_map["staff"].id,
            full_name="Rohan Kulkarni",
            email="rohan.staff@firstgear.in",
            phone="9822001003",
            password_hash=_checked_hash(pw_map["staff"], "rohan.staff@firstgear.in", "Rohan Kulkarni"),
        )
        db.add_all([admin_u, staff_u1, staff_u2])
        db.flush()

        # 3. Four exact courses
        c_two = Course(
            code="TWO_WHEELER",
            name="Two-Wheeler",
            vehicle_type="scooter",
            fee=Decimal("3500.00"),
            total_lessons=10,
            lesson_duration_minutes=30,
            includes_pickup=False,
            includes_theory=True,
            road_signs_class_included=True,
            simulator_sessions_included=0,
            includes_licence_assistance=False,
            licence_service_fee=Decimal("0.00"),
            is_per_lesson=False,
            description="10 riding lessons of 30 minutes on a scooter plus a road signs class.",
        )
        c_car = Course(
            code="CAR_LEARNER",
            name="Car Learner",
            vehicle_type="car",
            fee=Decimal("7500.00"),
            total_lessons=20,
            lesson_duration_minutes=45,
            includes_pickup=True,
            includes_theory=True,
            road_signs_class_included=True,
            simulator_sessions_included=4,
            includes_licence_assistance=False,
            licence_service_fee=Decimal("0.00"),
            is_per_lesson=False,
            description="20 driving lessons of 45 minutes in a dual-control car, with home pick-up, theory classes and 4 simulator sessions.",
        )
        c_car_lic = Course(
            code="CAR_LICENCE",
            name="Car + Licence",
            vehicle_type="car",
            fee=Decimal("10500.00"),
            total_lessons=20,
            lesson_duration_minutes=45,
            includes_pickup=True,
            includes_theory=True,
            road_signs_class_included=True,
            simulator_sessions_included=4,
            includes_licence_assistance=True,
            licence_service_fee=Decimal("3000.00"),
            is_per_lesson=False,
            description="Everything in Car Learner plus licence form assistance, RTO test booking and school car on test day.",
        )
        c_ref = Course(
            code="REFRESHER",
            name="Refresher",
            vehicle_type="car",
            fee=Decimal("700.00"),
            total_lessons=1,
            lesson_duration_minutes=60,
            includes_pickup=True,
            includes_theory=False,
            road_signs_class_included=False,
            simulator_sessions_included=0,
            includes_licence_assistance=False,
            licence_service_fee=Decimal("0.00"),
            is_per_lesson=True,
            description="One-hour confidence-building lesson for existing licence holders.",
        )
        db.add_all([c_two, c_car, c_car_lic, c_ref])
        db.flush()
        courses = [c_two, c_car, c_car_lic, c_ref]

        # 4. 10 Instructors (3 women, morning/evening/both shifts)
        inst_specs = [
            ("Rohit Patil", "rohit.inst@firstgear.in", "9823011001", "male", "morning", "car", 320, 8),
            ("Priya Sawant", "priya.inst@firstgear.in", "9823011002", "female", "both", "both", 350, 6),
            ("Suresh More", "suresh.inst@firstgear.in", "9823011003", "male", "evening", "car", 310, 10),
            ("Anjali Kale", "anjali.inst@firstgear.in", "9823011004", "female", "morning", "scooter", 280, 5),
            ("Deepak Shinde", "deepak.inst@firstgear.in", "9823011005", "male", "both", "car", 330, 7),
            ("Mahesh Jadhav", "mahesh.inst@firstgear.in", "9823011006", "male", "morning", "both", 320, 9),
            ("Kavita Nair", "kavita.inst@firstgear.in", "9823011007", "female", "evening", "car", 340, 4),
            ("Ganesh Pawar", "ganesh.inst@firstgear.in", "9823011008", "male", "evening", "scooter", 270, 5),
            ("Sandeep Bhosale", "sandeep.inst@firstgear.in", "9823011009", "male", "morning", "car", 315, 6),
            ("Nikhil Chavan", "nikhil.inst@firstgear.in", "9823011010", "male", "both", "both", 300, 4),
        ]
        instructors = []
        for idx, (name, email, phone, gender, shift, spec, rate, exp) in enumerate(inst_specs, start=1):
            u = User(
                role_id=role_map["instructor"].id,
                full_name=name,
                email=email,
                phone=phone,
                password_hash=_checked_hash(pw_map["instructor"], email, name),
            )
            db.add(u)
            db.flush()
            inst = Instructor(
                user_id=u.id,
                employee_code=f"INST-{idx:02d}",
                gender=gender,
                shift_type=shift,
                specialization=spec,
                hourly_rate=Decimal(str(rate)),
                license_number=f"MH12-TR-{2015 + idx:04d}00{idx}",
                experience_years=exp,
                phone=phone,
                joining_date=today - timedelta(days=365 * min(exp, 4)),
            )
            db.add(inst)
            db.flush()
            instructors.append(inst)

        # 5. 12 dual-control cars + 6 scooters (18 vehicles)
        car_models = [
            "Maruti Suzuki Swift", "Hyundai Grand i10 Nios", "Maruti Suzuki WagonR",
            "Tata Tiago", "Maruti Suzuki Baleno", "Hyundai i20",
            "Maruti Suzuki Swift", "Maruti Suzuki Celerio", "Tata Altroz",
            "Honda Amaze", "Maruti Suzuki Dzire", "Hyundai Grand i10 Nios",
        ]
        cars = []
        for i in range(1, 13):
            ins_exp = today + timedelta(days=12 if i == 4 else 120 + i * 10)
            puc_exp = today + timedelta(days=18 if i == 7 else 90 + i * 7)
            next_svc = today + timedelta(days=5 if i == 3 else 45 + i * 5)
            v = Vehicle(
                vehicle_code=f"CAR-{i:02d}",
                registration_no=f"MH-12-FG-{1000 + i * 11}",
                vehicle_type="car",
                make_model=car_models[i - 1],
                year=2022 + (i % 3),
                dual_control=True,
                fuel_type="cng" if i in (3, 8) else "petrol",
                odometer_km=18000 + i * 3200,
                insurance_expiry=ins_exp,
                puc_expiry=puc_exp,
                fitness_expiry=today + timedelta(days=400 + i * 15),
                last_service_date=today - timedelta(days=85 if i == 3 else 30),
                next_service_due=next_svc,
                status="maintenance" if i == 3 else "available",
                breakdown_count=3 if i == 7 else (1 if i in (3, 11) else 0),
                assigned_instructor_id=instructors[(i - 1) % 7].id,
            )
            db.add(v)
            db.flush()
            cars.append(v)

        scooter_models = [
            "Honda Activa 6G", "TVS Jupiter 125", "Suzuki Access 125",
            "Honda Activa 6G", "TVS Jupiter", "Yamaha Fascino",
        ]
        scooters = []
        for i in range(1, 7):
            v = Vehicle(
                vehicle_code=f"SCT-{i:02d}",
                registration_no=f"MH-12-SG-{2100 + i * 17}",
                vehicle_type="scooter",
                make_model=scooter_models[i - 1],
                year=2023 + (i % 2),
                dual_control=False,
                fuel_type="petrol",
                odometer_km=7500 + i * 1100,
                insurance_expiry=today + timedelta(days=7 if i == 2 else 180 + i * 12),
                puc_expiry=today + timedelta(days=110 + i * 10),
                fitness_expiry=today + timedelta(days=500),
                last_service_date=today - timedelta(days=40),
                next_service_due=today + timedelta(days=50),
                status="available",
                breakdown_count=1 if i == 5 else 0,
                assigned_instructor_id=instructors[3 if i % 2 == 0 else 7].id,
            )
            db.add(v)
            db.flush()
            scooters.append(v)

        # 6. 20 Learners across Pune
        learner_specs = [
            ("Aarav Kulkarni", "aarav@firstgear.in", "9850100001", 19, "male", "Kothrud, Pune", "car", False, True, c_car_lic, 12),
            ("Meera Deshpande", "meera@firstgear.in", "9850100002", 24, "female", "Baner, Pune", "car", True, False, c_car_lic, 8),
            ("Rohan Gokhale", "rohan.g@firstgear.in", "9850100003", 20, "male", "Shivajinagar, Pune", "scooter", False, False, c_two, 6),
            ("Sneha Patwardhan", "sneha.p@firstgear.in", "9850100004", 27, "female", "Aundh, Pune", "car", True, True, c_car, 14),
            ("Siddharth Naik", "siddharth@firstgear.in", "9850100005", 29, "male", "Wakad, Pune", "car", False, True, c_car_lic, 20),
            ("Tanvi Joshi", "tanvi@firstgear.in", "9850100006", 18, "female", "Deccan, Pune", "scooter", True, False, c_two, 4),
            ("Aditya Rao", "aditya@firstgear.in", "9850100007", 31, "male", "Viman Nagar, Pune", "car", False, True, c_ref, 1),
            ("Pooja Kulkarni", "pooja@firstgear.in", "9850100008", 23, "female", "Kothrud, Pune", "car", True, True, c_car_lic, 10),
            ("Omkar Bapat", "omkar@firstgear.in", "9850100009", 21, "male", "Hadapsar, Pune", "car", False, True, c_car, 15),
            ("Neha Apte", "neha@firstgear.in", "9850100010", 26, "female", "Karve Nagar, Pune", "scooter", True, True, c_two, 10),
            ("Pranav Phadke", "pranav@firstgear.in", "9850100011", 34, "male", "Bavdhan, Pune", "car", False, True, c_car_lic, 18),
            ("Ishita Verma", "ishita@firstgear.in", "9850100012", 22, "female", "Pashan, Pune", "car", True, False, c_car, 5),
            ("Karan Malhotra", "karan@firstgear.in", "9850100013", 25, "male", "Koregaon Park, Pune", "car", False, True, c_car_lic, 16),
            ("Divya Menon", "divya@firstgear.in", "9850100014", 28, "female", "Magarpatta, Pune", "scooter", True, True, c_two, 7),
            ("Harshad Sathe", "harshad@firstgear.in", "9850100015", 19, "male", "Bibwewadi, Pune", "car", False, False, c_car_lic, 3),
            ("Riya Shah", "riya@firstgear.in", "9850100016", 20, "female", "SB Road, Pune", "scooter", True, False, c_two, 2),
            ("Varun Iyer", "varun@firstgear.in", "9850100017", 36, "male", "Aundh, Pune", "car", False, True, c_ref, 0),
            ("Shruti Modak", "shruti@firstgear.in", "9850100018", 24, "female", "Warje, Pune", "car", True, True, c_car_lic, 11),
            ("Tejas Rane", "tejas@firstgear.in", "9850100019", 22, "male", "Swargate, Pune", "car", False, True, c_car, 9),
            ("Ananya Pillai", "ananya@firstgear.in", "9850100020", 21, "female", "Camp, Pune", "scooter", True, True, c_two, 8),
        ]

        learners = []
        enrollments = []
        for idx, (name, email, phone, age, gender, addr, vpref, pref_w, has_ll, course, done_cnt) in enumerate(learner_specs, start=1):
            u = User(
                role_id=role_map["learner"].id,
                full_name=name,
                email=email,
                phone=phone,
                password_hash=_checked_hash(pw_map["learner"], email, name),
            )
            db.add(u)
            db.flush()
            lrn = Learner(
                user_id=u.id,
                learner_code=f"FG-L{idx:04d}",
                full_name=name,
                email=email,
                phone=phone,
                age=age,
                gender=gender,
                address=addr,
                pickup_address=addr if course.includes_pickup else None,
                preferred_time_slot="07:00 AM" if idx % 2 == 1 else "06:00 PM",
                vehicle_preference=vpref,
                prefer_woman_instructor=pref_w,
                has_existing_ll=has_ll,
                existing_ll_number=f"MH12-2026-LL{idx:04d}" if has_ll else None,
                has_permanent_dl=(idx in (5, 7, 17)),
            )
            db.add(lrn)
            db.flush()
            learners.append(lrn)

            pref_veh = cars[idx % 12] if course.vehicle_type == "car" else scooters[idx % 6]
            if idx == 1:
                pref_veh = cars[6]  # Aarav practises in CAR-07 for the breakdown story!
            enr = Enrollment(
                enrollment_code=f"FG-E{idx:04d}",
                learner_id=lrn.id,
                course_id=course.id,
                preferred_vehicle_id=pref_veh.id,
                preferred_instructor_id=instructors[1 if pref_w else (idx % 6)].id,
                enrolled_date=today - timedelta(days=28 - (idx % 15)),
                total_lessons=course.total_lessons,
                completed_lessons=min(done_cnt, course.total_lessons),
                simulator_sessions_completed=min(2, course.simulator_sessions_included) if done_cnt > 5 else 0,
                status="completed" if done_cnt >= course.total_lessons else "active",
                review_requested=(idx == 5),
                review_rating=(5 if idx == 5 else None),
                review_comment=("Great instructors and very patient during hill-start training!" if idx == 5 else None),
            )
            db.add(enr)
            db.flush()
            enrollments.append((lrn, enr, course, pref_veh))

            # Invoice & payments (mix of paid, partial, unpaid over last 7 days)
            taxable = Decimal(str(course.fee))
            gst_amt = (taxable * Decimal("0.18")).quantize(Decimal("0.01"))
            govt_amt = Decimal("400.00") if course.includes_licence_assistance else Decimal("0.00")
            total = taxable + gst_amt + govt_amt
            if idx % 3 == 0:
                paid = total
                inv_status = "paid"
            elif idx % 4 == 0:
                paid = Decimal("0.00")
                inv_status = "unpaid"
            else:
                paid = (total / Decimal("2")).quantize(Decimal("0.01"))
                inv_status = "partial"

            inv = Invoice(
                invoice_number=f"FG-{today.year}-{idx:04d}",
                learner_id=lrn.id,
                enrollment_id=enr.id,
                issue_date=today - timedelta(days=idx % 10),
                due_date=today + timedelta(days=20),
                course_fee=Decimal(str(course.fee - course.licence_service_fee)),
                extra_lesson_fee=Decimal("0.00"),
                licence_service_fee=Decimal(str(course.licence_service_fee)),
                taxable_amount=taxable,
                gst_applicable=True,
                gst_rate=Decimal("18.00"),
                gst_amount=gst_amt,
                govt_fee_amount=govt_amt,
                total_amount=total,
                paid_amount=paid,
                status=inv_status,
                notes="Demo invoice — GST configurable & govt fee listed separately.",
            )
            db.add(inv)
            db.flush()
            if paid > 0:
                method = ["upi", "card", "cash"][idx % 3]
                db.add(
                    Payment(
                        invoice_id=inv.id,
                        learner_id=lrn.id,
                        amount=paid,
                        payment_method=method,
                        payment_date=today - timedelta(days=idx % 7),
                        reference_no=f"UTR{20261200 + idx}" if method == "upi" else f"POS{5500 + idx}",
                        received_by_id=staff_u1.id,
                        notes="Joining payment",
                    )
                )

        # 7. Linked Parent for Aarav (consent granted!)
        parent_u = User(
            role_id=role_map["parent"].id,
            full_name="Rajesh Kulkarni",
            email="rajesh.parent@firstgear.in",
            phone="9822990001",
            password_hash=_checked_hash(pw_map["parent"], "rajesh.parent@firstgear.in", "Rajesh Kulkarni"),
        )
        db.add(parent_u)
        db.flush()
        db.add(
            Parent(
                user_id=parent_u.id,
                learner_id=learners[0].id,
                relationship_type="father",
                consent_granted=True,
                consent_granted_at=datetime.now(timezone.utc),
            )
        )

        # 8. Sample Enquiries
        enq_data = [
            ("Kunal Deshmukh", "9765001101", "kunal@example.com", 18, "walk_in", c_car_lic.id, "car", False, False, "Father walked in to enroll son who turned 18."),
            ("Shreya Bhat", "9765001102", "shreya@example.com", 21, "call", c_two.id, "scooter", False, True, "College student asking for morning scooter slot."),
            ("Rohan Malhotra", "9765001103", "rohan.m@example.com", 28, "whatsapp", c_car.id, "car", True, False, "Nervous beginner requested a trial lesson first."),
            ("Pratiksha More", "9765001104", "pratiksha@example.com", 25, "whatsapp", c_car_lic.id, "car", False, True, "Requested a woman instructor & home pick-up in Kothrud."),
            ("Samarth Kulkarni", "9765001105", "samarth@example.com", 32, "call", c_ref.id, "car", False, False, "Has old DL, wants 3 refresher highway hours."),
            ("Aarav Kulkarni", "9850100001", "aarav@firstgear.in", 19, "walk_in", c_car_lic.id, "car", False, False, "Converted to enrolled learner."),
        ]
        for idx, (n, ph, em, age, src, cid, vp, trial, prefw, note) in enumerate(enq_data):
            db.add(
                Enquiry(
                    full_name=n,
                    phone=ph,
                    email=em,
                    age=age,
                    source=src,
                    interested_course_id=cid,
                    vehicle_preference=vp,
                    pickup_address="Kothrud, Pune" if vp == "car" else None,
                    preferred_time_slot="07:00 AM",
                    wants_trial=trial,
                    trial_lesson_date=today + timedelta(days=1) if trial else None,
                    trial_status="scheduled" if trial else None,
                    prefer_woman_instructor=prefw,
                    status="converted" if idx == 5 else ("trial_scheduled" if trial else ("contacted" if idx == 1 else "new")),
                    converted_learner_id=learners[0].id if idx == 5 else None,
                    notes=note,
                    assigned_to_id=staff_u1.id,
                )
            )

        # 9. Lessons (Completed + Today's 7 AM rush + Tomorrow)
        # Completed lessons with progress for Aarav (exact PDF scenario: steering OK, hill start & reverse parking need work!)
        aarav_lrn, aarav_enr, aarav_course, aarav_car = enrollments[0]
        for k in range(1, 5):
            d = today - timedelta(days=10 - k * 2)
            lsn = Lesson(
                enrollment_id=aarav_enr.id,
                learner_id=aarav_lrn.id,
                instructor_id=instructors[0].id,
                vehicle_id=aarav_car.id,  # CAR-07
                lesson_number=k + 8,
                scheduled_date=d,
                start_time=time(7, 0),
                end_time=time(7, 45),
                duration_minutes=45,
                lesson_type="regular",
                status="completed",
            )
            db.add(lsn)
            db.flush()
            db.add(LessonBooking(lesson_id=lsn.id, pickup_required=True, pickup_address=aarav_lrn.pickup_address))
            db.add(
                LessonProgress(
                    lesson_id=lsn.id,
                    learner_id=aarav_lrn.id,
                    instructor_id=instructors[0].id,
                    lesson_number=lsn.lesson_number,
                    recorded_date=d,
                    skills_practised="Steering, Clutch control, Reverse parking, Hill start",
                    steering_score=4,
                    braking_score=4,
                    parking_score=2 if k < 4 else 3,
                    reversing_score=2,
                    hill_start_score=2,
                    road_awareness_score=3 + (1 if k == 4 else 0),
                    overall_readiness=56 + k * 4,
                    comments="Steering & city traffic look steady. Needs focused practice on slope hill-start clutch bite point and reverse parking.",
                )
            )

        # Today's scheduled lessons (no overlap!)
        today_slots = [
            (0, 0, cars[6], time(7, 0), 45),    # Aarav in CAR-07 at 07:00
            (1, 1, cars[0], time(7, 0), 45),    # Meera w/ Priya (woman inst)
            (2, 3, scooters[0], time(7, 30), 30),
            (3, 6, cars[1], time(16, 0), 45),
            (4, 2, cars[4], time(17, 0), 45),
            (5, 3, scooters[1], time(8, 30), 30),
            (7, 1, cars[5], time(18, 0), 45),
            (8, 4, cars[7], time(9, 0), 45),
        ]
        for enr_idx, inst_idx, veh, st, dur in today_slots:
            lrn, enr, course, _ = enrollments[enr_idx]
            end_min = st.hour * 60 + st.minute + dur
            lsn = Lesson(
                enrollment_id=enr.id,
                learner_id=lrn.id,
                instructor_id=instructors[inst_idx].id,
                vehicle_id=veh.id,
                lesson_number=enr.completed_lessons + 1,
                scheduled_date=today,
                start_time=st,
                end_time=time(end_min // 60, end_min % 60),
                duration_minutes=dur,
                lesson_type="regular",
                status="scheduled",
            )
            db.add(lsn)
            db.flush()
            db.add(
                LessonBooking(
                    lesson_id=lsn.id,
                    pickup_required=course.includes_pickup,
                    pickup_address=lrn.pickup_address,
                    prefer_woman_instructor=lrn.prefer_woman_instructor,
                )
            )

        # Tomorrow's lesson for Aarav (also in CAR-07 so breakdown reassignment demo shines!)
        tomorrow_lsn = Lesson(
            enrollment_id=aarav_enr.id,
            learner_id=aarav_lrn.id,
            instructor_id=instructors[0].id,
            vehicle_id=cars[6].id,
            lesson_number=14,
            scheduled_date=today + timedelta(days=1),
            start_time=time(7, 0),
            end_time=time(7, 45),
            duration_minutes=45,
            lesson_type="regular",
            status="scheduled",
        )
        db.add(tomorrow_lsn)
        db.flush()
        db.add(LessonBooking(lesson_id=tomorrow_lsn.id, pickup_required=True, pickup_address=aarav_lrn.pickup_address))

        # Extra completed lessons across instructors for rich analytics & payouts
        for inst_idx in range(10):
            enr_i = enrollments[inst_idx % len(enrollments)]
            v_i = scooters[inst_idx % 6] if enr_i[2].vehicle_type == "scooter" else cars[inst_idx % 12]
            dur = enr_i[2].lesson_duration_minutes
            for d_off in (2, 4, 6):
                sh = 10 if d_off % 2 == 0 else 15
                em = sh * 60 + dur
                lsn = Lesson(
                    enrollment_id=enr_i[1].id,
                    learner_id=enr_i[0].id,
                    instructor_id=instructors[inst_idx].id,
                    vehicle_id=v_i.id,
                    lesson_number=2,
                    scheduled_date=today - timedelta(days=d_off),
                    start_time=time(sh, 0),
                    end_time=time(em // 60, em % 60),
                    duration_minutes=dur,
                    lesson_type="regular",
                    status="completed",
                )
                db.add(lsn)

        # 10. Licence & RTO records (showing every stage + expiring alert + pass/fail!)
        lic_cases = [
            (0, "eligible_for_test", "verified", today - timedelta(days=45), today + timedelta(days=135), None),
            (1, "ll_applied", "pending", None, None, None),
            (3, "ll_issued", "verified", today - timedelta(days=12), today + timedelta(days=168), None),
            (4, "dl_obtained", "verified", today - timedelta(days=90), today + timedelta(days=90), "MH12-2026-DL0005"),
            (7, "test_booked", "verified", today - timedelta(days=162), today + timedelta(days=18), None),  # Expiring soon!
            (10, "retest_needed", "verified", today - timedelta(days=70), today + timedelta(days=110), None),
            (12, "docs_collected", "pending", None, None, None),
        ]
        for l_idx, stage, dstat, iss, exp, dln in lic_cases:
            lrn, enr, _, pref_v = enrollments[l_idx]
            rec = LicenceRecord(
                learner_id=lrn.id,
                enrollment_id=enr.id,
                stage=stage,
                doc_verification_status=dstat,
                ll_application_no=f"MH12-APP-2026-{100 + l_idx}",
                ll_number=f"MH12-LL-2026-{500 + l_idx}" if iss else None,
                ll_issue_date=iss,
                ll_expiry_date=exp,
                dl_number=dln,
                dl_obtained_date=today - timedelta(days=5) if dln else None,
            )
            db.add(rec)
            db.flush()
            if l_idx == 4:
                db.add(RTOTest(licence_record_id=rec.id, learner_id=lrn.id, attempt_number=1, test_date=today - timedelta(days=5), assigned_vehicle_id=pref_v.id, used_preferred_vehicle=True, result="passed", examiner_notes="Smooth 8-track and parallel parking."))
            elif l_idx == 7:
                db.add(RTOTest(licence_record_id=rec.id, learner_id=lrn.id, attempt_number=1, test_date=today + timedelta(days=5), assigned_vehicle_id=pref_v.id, used_preferred_vehicle=True, result="pending"))
            elif l_idx == 10:
                db.add(RTOTest(licence_record_id=rec.id, learner_id=lrn.id, attempt_number=1, test_date=today - timedelta(days=10), assigned_vehicle_id=pref_v.id, used_preferred_vehicle=True, result="failed", extra_lessons_recommended=3, examiner_notes="Stalled on hill ramp — recommend 3 extra clutch lessons."))

        # 11. Fleet maintenance, fuel & traced traffic fines
        db.add_all([
            VehicleMaintenance(vehicle_id=cars[6].id, record_type="breakdown", description="Battery died during morning pickup", service_date=today - timedelta(days=14), cost=Decimal("4200.00"), vendor="Exide Pune", status="completed", reported_by_id=admin_u.id),
            VehicleMaintenance(vehicle_id=cars[6].id, record_type="repair", description="Starter motor carbon brush replacement", service_date=today - timedelta(days=3), cost=Decimal("3100.00"), vendor="Shree Auto Garage", status="completed", reported_by_id=admin_u.id),
            VehicleMaintenance(vehicle_id=cars[2].id, record_type="service", description="Periodic 30,000 km service & brake pads", service_date=today - timedelta(days=2), cost=Decimal("5800.00"), vendor="Maruti Service Kothrud", status="in_progress", reported_by_id=staff_u1.id),
            VehicleMaintenance(vehicle_id=cars[0].id, record_type="service", description="Oil & air filter change", service_date=today - timedelta(days=20), cost=Decimal("2400.00"), vendor="Maruti Service Pune", status="completed", reported_by_id=staff_u1.id),
        ])
        for v_idx in range(6):
            db.add(FuelExpense(vehicle_id=cars[v_idx].id, fill_date=today - timedelta(days=v_idx + 1), liters=Decimal("22.50"), cost=Decimal("2340.00"), odometer_km=cars[v_idx].odometer_km, station="HP Petrol Pump, FC Road", recorded_by_id=staff_u1.id))
        db.add(FuelExpense(vehicle_id=cars[6].id, fill_date=today - timedelta(days=2), liters=Decimal("18.00"), cost=Decimal("1872.00"), station="IndianOil, Kothrud", recorded_by_id=staff_u1.id))
        db.add(FuelExpense(vehicle_id=scooters[0].id, fill_date=today - timedelta(days=3), liters=Decimal("4.50"), cost=Decimal("468.00"), station="BPCL, Deccan", recorded_by_id=staff_u1.id))

        # Traced red-light traffic fine on CAR-07
        db.add(
            TrafficFine(
                vehicle_id=cars[6].id,
                instructor_id=instructors[0].id,
                lesson_id=1,
                violation_date=today - timedelta(days=8),
                incident_clock="07:20",
                violation_type="Red Light Signal Jump (FC Road Junction)",
                challan_number="MH12-ECH-998812",
                amount=Decimal("1000.00"),
                status="unpaid",
                notes="Automatically traced to Rohit Patil via lesson log.",
            )
        )

        # 12. Indian Road-Signs & Traffic Rules Question Bank (16 questions)
        questions_data = [
            ("road_signs", "STOP", "What does an octagonal red sign with white 'STOP' mean?", "Slow down and proceed", "Come to a complete halt before the stop line and proceed only when safe", "Sound horn and continue", "Park on the left", "B", "An octagonal STOP sign is mandatory — always halt completely."),
            ("road_signs", "NO_PARKING", "What does a blue circle with red border and single diagonal red slash indicate?", "No Stopping", "No Parking", "One Way", "No Entry", "B", "Single slash = No Parking. Cross (X) = No Stopping or Standing."),
            ("road_signs", "NO_ENTRY", "A red circle with a white horizontal bar across the centre means:", "No Entry", "Hospital Ahead", "Speed Breaker", "Roundabout", "A", "This prohibitory sign forbids vehicles from entering the road."),
            ("road_signs", "U_TURN_PROHIBITED", "What does a U-turn arrow crossed with a red slash signify?", "Mandatory U-turn", "No U-turn allowed", "Sharp left curve", "Two-way traffic", "B", "Taking a U-turn here is prohibited and unsafe."),
            ("road_signs", "SCHOOL_AHEAD", "A red triangle showing two children walking warns you of:", "Pedestrian crossing only", "School ahead — slow down and watch for children", "Playground parking", "No pedestrians allowed", "B", "Cautionary triangular signs alert drivers to upcoming hazards."),
            ("road_signs", "SPEED_LIMIT_40", "A circular sign showing '40' inside a red border means:", "Minimum speed 40 km/h", "Maximum permissible speed 40 km/h", "Distance to city 40 km", "Highway number 40", "B", "Never exceed the posted maximum speed limit."),
            ("road_signs", "GIVE_WAY", "An inverted red-bordered white triangle means:", "Stop immediately", "Give way to traffic on the right/main road", "Turn right only", "Priority road ahead", "B", "Yield to vehicles already on the major road or roundabout."),
            ("road_signs", "HORN_PROHIBITED", "Where would you typically see the Horn Prohibited sign?", "Highway toll plaza", "Hospitals and silent zones", "Railway station exit", "Hill hair-pin bends", "B", "Silence zones include hospitals, schools, and courts."),
            ("traffic_rules", None, "On a two-way road, which side should you overtake another vehicle from?", "Always from the left", "From the right (unless the vehicle signals a right turn)", "From whichever side has space", "Only at junctions", "B", "Under Indian road rules, overtake on the right side."),
            ("traffic_rules", None, "What is the minimum waiting period after receiving a Learner's Licence before taking the Permanent Driving Test?", "7 days", "15 days", "30 days", "90 days", "C", "Under the Motor Vehicles Act, you must wait at least 30 days."),
            ("traffic_rules", None, "For how long is an Indian Learner's Licence valid?", "3 months", "6 months", "1 year", "5 years", "B", "A Learner's Licence remains valid for 6 months from issue."),
            ("traffic_rules", None, "When entering a roundabout, who has the right of way?", "Vehicles entering from the left", "Vehicles already inside the roundabout", "The largest vehicle", "Vehicles sounding their horn", "B", "Always yield to traffic already moving inside the roundabout."),
            ("safety", None, "While driving downhill on a steep slope, which gear practice is safest?", "Shift to neutral to save fuel", "Use a lower gear for engine braking", "Turn off the engine", "Ride the clutch continuously", "B", "Lower gear provides engine braking and prevents brake fade."),
            ("safety", None, "Which documents must a driver carry (physically or digitally via DigiLocker/mParivahan)?", "Only Aadhaar card", "Driving Licence, RC, Insurance and PUC", "Only fuel receipts", "Passport only", "B", "DL, RC, valid Insurance, and PUC are mandatory."),
            ("penalties", None, "What must you do when an ambulance with flashing lights approaches from behind?", "Maintain speed", "Move safely to the side and give free passage", "Follow closely behind it", "Flash your hazard lights and stop in the middle", "B", "Blocking an emergency vehicle is an offence and endangers lives."),
            ("traffic_rules", None, "What does a flashing amber traffic light at an intersection indicate?", "Stop and wait for green", "Slow down and proceed with caution", "Road closed", "Accelerate to clear junction", "B", "Flashing amber cautions drivers to slow down and check cross traffic."),
        ]
        for cat, sc, qt, oa, ob, oc, od, co, exp in questions_data:
            db.add(
                Question(
                    category=cat,
                    sign_code=sc,
                    question_text=qt,
                    option_a=oa,
                    option_b=ob,
                    option_c=oc,
                    option_d=od,
                    correct_option=co,
                    explanation=exp,
                )
            )

        mt1 = MockTest(title="Full Learner's Licence Mock Test", description="Mixed road signs, traffic rules, safety & penalties — mimics the real RTO computer test.", category="mixed", question_count=10, duration_minutes=10, pass_percentage=60)
        mt2 = MockTest(title="Road Signs Rapid Fire", description="Identify mandatory, cautionary, and informatory Indian road signs quickly.", category="road_signs", question_count=8, duration_minutes=6, pass_percentage=75)
        mt3 = MockTest(title="Traffic Rules & Safety Check", description="Right of way, LL validity, overtaking & hill-driving safety.", category="traffic_rules", question_count=5, duration_minutes=5, pass_percentage=60)
        db.add_all([mt1, mt2, mt3])
        db.flush()

        db.add(TestResult(mock_test_id=mt1.id, learner_id=learners[0].id, total_questions=10, correct_answers=8, score_percentage=80, passed=True, time_taken_seconds=245))
        db.add(TestResult(mock_test_id=mt2.id, learner_id=learners[1].id, total_questions=8, correct_answers=5, score_percentage=63, passed=False, time_taken_seconds=210))

        # 13. Starter documents, leave history, sample payouts & notifications
        from app.core.config import get_settings as _get_settings
        _upload_dir = _get_settings().upload_path
        sample_docs = [
            ("id_proof", "aarav_aadhaar_sample.txt", "verified"),
            ("address_proof", "aarav_address_proof_sample.txt", "verified"),
            ("photo", "aarav_passport_photo_sample.txt", "pending"),
        ]
        for dtype, fname, vstat in sample_docs:
            stored = f"seed_{learners[0].id}_{dtype}_{fname}"
            fpath = _upload_dir / stored
            if not fpath.exists():
                fpath.write_text(f"FirstGear demo document placeholder: {fname} (for {learners[0].full_name})\n", encoding="utf-8")
            db.add(
                Document(
                    learner_id=learners[0].id,
                    doc_type=dtype,
                    original_filename=fname,
                    stored_filename=stored,
                    mime_type="text/plain",
                    verification_status=vstat,
                    verified_by_id=staff_u1.id if vstat == "verified" else None,
                )
            )

        # Sample instructor leave (covered past leave + upcoming afternoon leave)
        db.add_all([
            InstructorLeave(
                instructor_id=instructors[5].id,
                leave_date=today - timedelta(days=5),
                shift="full_day",
                reason="Family function (covered by Rohit)",
                status="covered",
            ),
            InstructorLeave(
                instructor_id=instructors[8].id,
                leave_date=today + timedelta(days=2),
                shift="morning",
                reason="Medical checkup",
                status="reported",
            ),
        ])

        # Sample operational expenses (Pune branch)
        db.add_all([
            Expense(category="rent", description="FC Road Branch Office Rent (Monthly)", amount=Decimal("32000.00"), expense_date=today - timedelta(days=5), vendor="Deccan Properties Pvt Ltd", payment_method="bank", recorded_by_id=admin_u.id),
            Expense(category="insurance", description="Fleet Comprehensive Insurance Renewal (Batch)", amount=Decimal("14500.00"), expense_date=today - timedelta(days=9), vendor="New India Assurance", payment_method="upi", recorded_by_id=admin_u.id),
            Expense(category="utilities", description="Electricity, Internet & Water", amount=Decimal("4800.00"), expense_date=today - timedelta(days=3), vendor="MSEDCL Pune", payment_method="upi", recorded_by_id=staff_u1.id),
            Expense(category="marketing", description="Instagram & Google Local Ads (Pune)", amount=Decimal("6500.00"), expense_date=today - timedelta(days=7), vendor="Meta / Google", payment_method="card", recorded_by_id=admin_u.id),
        ])

        # Sample calculated instructor payouts for last 14 days
        period_start = today - timedelta(days=14)
        for inst in instructors[:5]:
            comp_lsns = (
                db.query(Lesson)
                .filter(
                    Lesson.instructor_id == inst.id,
                    Lesson.status == "completed",
                    Lesson.scheduled_date >= period_start,
                    Lesson.scheduled_date <= today,
                )
                .all()
            )
            if comp_lsns:
                mins = sum(x.duration_minutes for x in comp_lsns)
                hrs = (Decimal(mins) / Decimal("60")).quantize(Decimal("0.01"))
                rate = Decimal(str(inst.hourly_rate)).quantize(Decimal("0.01"))
                amt = (hrs * rate).quantize(Decimal("0.01"))
                db.add(
                    InstructorPayout(
                        instructor_id=inst.id,
                        period_start=period_start,
                        period_end=today,
                        lessons_count=len(comp_lsns),
                        hours_taught=hrs,
                        hourly_rate=rate,
                        total_amount=amt,
                        status="paid" if inst.id == instructors[0].id else "pending",
                        paid_date=today - timedelta(days=1) if inst.id == instructors[0].id else None,
                    )
                )

        # Second sample parent (unconsented, to demonstrate consent enforcement)
        p2_u = User(
            role_id=role_map["parent"].id,
            full_name="Sunita Nair (Parent)",
            email="sunita.parent@firstgear.in",
            phone="9822990022",
            password_hash=_checked_hash(pw_map["parent"], "sunita.parent@firstgear.in", "Sunita Nair (Parent)"),
            is_active=True,
        )
        db.add(p2_u)
        db.flush()
        db.add(
            Parent(
                user_id=p2_u.id,
                learner_id=learners[1].id,
                relationship_type="mother",
                consent_granted=False,
            )
        )

        db.add_all([
            Notification(user_id=admin_u.id, notif_type="licence", title="LL Expiry Alert", message="Pooja Kulkarni's Learner's Licence expires in 18 days. Prioritize RTO test!"),
            Notification(user_id=admin_u.id, notif_type="breakdown", title="Frequent Breakdowns: CAR-07", message="CAR-07 has recorded 3 breakdowns recently. Consider preventive overhaul."),
            Notification(user_id=learners[0].user_id, notif_type="reminder", title="Tomorrow's 7:00 AM Lesson", message="Reminder: Lesson #14 is booked for tomorrow at 07:00 in CAR-07 with Rohit Patil."),
        ])

        db.commit()
        print("FirstGear Driving School database seeded successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_all()
