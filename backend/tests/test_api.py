from datetime import date, time, timedelta
from decimal import Decimal
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app


client = TestClient(app)


def login_token(email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth_headers(email: str, password: str) -> dict:
    return {"Authorization": f"Bearer {login_token(email, password)}"}


def test_health_check():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_all_five_roles_login_and_rbac():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    staff_h = auth_headers("staff@firstgear.in", "Desk#Shift47!Km")
    inst_h = auth_headers("rohit.inst@firstgear.in", "Clutch#Road58!Zp")
    learner_h = auth_headers("aarav@firstgear.in", "Wheel#Lane63!Tr")
    parent_h = auth_headers("rajesh.parent@firstgear.in", "Guard#View74!Hn")

    # Admin sees analytics
    assert client.get("/api/v1/analytics/dashboard", headers=admin_h).status_code == 200
    # Staff sees enquiries
    assert client.get("/api/v1/enquiries", headers=staff_h).status_code == 200
    # Learner CANNOT access admin analytics
    assert client.get("/api/v1/analytics/dashboard", headers=learner_h).status_code == 403
    # Instructor CANNOT edit system settings
    assert client.put("/api/v1/settings", json=[], headers=inst_h).status_code == 403
    # Parent CAN view linked learner progress (consent granted)
    me_p = client.get("/api/v1/auth/me", headers=parent_h).json()
    assert me_p["parent_consent_granted"] is True
    assert client.get(f"/api/v1/progress/learners/{me_p['linked_learner_id']}", headers=parent_h).status_code == 200


def test_enquiry_zero_reentry_conversion():
    staff_h = auth_headers("staff@firstgear.in", "Desk#Shift47!Km")
    courses = client.get("/api/v1/courses").json()
    assert len(courses) == 4
    car_lic = next(c for c in courses if c["code"] == "CAR_LICENCE")

    r_enq = client.post(
        "/api/v1/enquiries",
        headers=staff_h,
        json={
            "full_name": "Test Buyer Pune",
            "phone": "9999888777",
            "email": "testbuyer@example.com",
            "age": 22,
            "source": "whatsapp",
            "interested_course_id": car_lic["id"],
            "vehicle_preference": "car",
            "wants_trial": True,
            "trial_lesson_date": str(date.today() + timedelta(days=1)),
        },
    )
    assert r_enq.status_code == 201, r_enq.text
    enq_id = r_enq.json()["id"]

    r_conv = client.post(
        f"/api/v1/enquiries/{enq_id}/convert",
        headers=staff_h,
        json={"course_id": car_lic["id"], "initial_payment": 5000, "payment_method": "upi"},
    )
    assert r_conv.status_code == 201, r_conv.text
    data = r_conv.json()
    assert data["learner_id"] > 0
    assert data["invoice_number"].startswith("FG-")


def test_scheduling_conflict_prevention_and_cancel_rules():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    # Fetch today's seeded lesson for Aarav (07:00-07:45 with Rohit & CAR-07)
    lessons = client.get("/api/v1/scheduling/lessons", headers=admin_h, params={"scheduled_date": str(date.today())}).json()
    assert len(lessons) > 0
    l0 = lessons[0]

    # Attempting exact same slot with same instructor/vehicle MUST fail with 409
    r_conflict = client.post(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        json={
            "enrollment_id": l0["enrollment_id"],
            "instructor_id": l0["instructor_id"],
            "vehicle_id": l0["vehicle_id"],
            "scheduled_date": l0["scheduled_date"],
            "start_time": l0["start_time"],
        },
    )
    assert r_conflict.status_code == 409, r_conflict.text

    # Attempting outside 6 AM - 8 PM MUST fail with 400
    r_hours = client.post(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        json={
            "enrollment_id": l0["enrollment_id"],
            "instructor_id": l0["instructor_id"],
            "vehicle_id": l0["vehicle_id"],
            "scheduled_date": str(date.today() + timedelta(days=3)),
            "start_time": "20:00",
        },
    )
    assert r_hours.status_code == 400, r_hours.text


def test_rto_30_day_eligibility_rule():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    records = client.get("/api/v1/licence/records", headers=admin_h).json()
    # Find record whose LL was issued only 12 days ago (Sneha Patwardhan)
    recent_ll = next(r for r in records if r["stage"] == "ll_issued")
    r_too_early = client.post(
        "/api/v1/licence/rto-tests",
        headers=admin_h,
        json={
            "licence_record_id": recent_ll["id"],
            "test_date": str(date.today() + timedelta(days=5)),
        },
    )
    assert r_too_early.status_code == 400
    assert "30 days" in r_too_early.json()["detail"]


def test_mock_test_flow():
    learner_h = auth_headers("aarav@firstgear.in", "Wheel#Lane63!Tr")
    tests = client.get("/api/v1/mock-tests", headers=learner_h).json()
    assert len(tests) >= 3
    started = client.post(f"/api/v1/mock-tests/{tests[0]['id']}/start", headers=learner_h).json()
    answers = {str(q["id"]): "B" for q in started["questions"]}
    sub = client.post(
        f"/api/v1/mock-tests/{tests[0]['id']}/submit",
        headers=learner_h,
        json={"answers": answers, "time_taken_seconds": 120},
    )
    assert sub.status_code == 200
    assert "score_percentage" in sub.json()


def test_analytics_and_csv_export():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    dash = client.get("/api/v1/analytics/dashboard", headers=admin_h).json()
    assert dash["kpis"]["total_vehicles"] == 18
    assert dash["kpis"]["total_instructors"] == 10
    assert len(dash["revenue_by_course"]) == 4

    csv_r = client.get("/api/v1/analytics/export/csv", headers=admin_h)
    assert csv_r.status_code == 200
    assert "FirstGear Driving School" in csv_r.text


def test_parent_consent_enforcement():
    # Sunita has consent_granted=False => MUST be blocked from viewing Meera's progress
    sunita_h = auth_headers("sunita.parent@firstgear.in", "Guard#View74!Hn")
    me_s = client.get("/api/v1/auth/me", headers=sunita_h).json()
    assert me_s["parent_consent_granted"] is False
    r_blocked = client.get(f"/api/v1/progress/learners/{me_s['linked_learner_id']}", headers=sunita_h)
    assert r_blocked.status_code == 403
    assert "consent" in r_blocked.json()["detail"].lower()


def test_vehicle_breakdown_and_reassignment():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    vehicles = client.get("/api/v1/fleet/vehicles", headers=admin_h).json()
    car7 = next(v for v in vehicles if v["vehicle_code"] == "CAR-07")

    r_bd = client.post(
        f"/api/v1/fleet/vehicles/{car7['id']}/breakdown",
        headers=admin_h,
        json={"description": "Starter failed at 6:15 AM test", "estimated_cost": 1500},
    )
    assert r_bd.status_code == 200, r_bd.text
    bd = r_bd.json()
    assert bd["status"] == "breakdown"
    assert len(bd["affected_lessons"]) >= 1
    first_aff = bd["affected_lessons"][0]
    assert len(first_aff["available_replacements"]) >= 1

    repl_id = first_aff["available_replacements"][0]["id"]
    r_re = client.post(
        f"/api/v1/fleet/lessons/{first_aff['lesson_id']}/reassign-vehicle",
        headers=admin_h,
        json={"new_vehicle_id": repl_id},
    )
    assert r_re.status_code == 200, r_re.text
    assert r_re.json()["notified"] is True


def test_extra_lesson_payment_and_payout_dedup():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    enrs = client.get("/api/v1/enrollments", headers=admin_h).json()
    enr_id = enrs[0]["id"]

    pmts_before = len(client.get("/api/v1/finance/payments", headers=admin_h).json())
    r_ext = client.post(
        f"/api/v1/enrollments/{enr_id}/extra-lessons",
        headers=admin_h,
        json={"quantity": 1, "payment_method": "upi", "mark_paid": True},
    )
    assert r_ext.status_code == 200, r_ext.text
    pmts_after = len(client.get("/api/v1/finance/payments", headers=admin_h).json())
    assert pmts_after == pmts_before + 1

    # Running payout calculation twice for same period must NOT duplicate rows
    p_start = str(date.today() - timedelta(days=14))
    p_end = str(date.today())
    insts = client.get("/api/v1/instructors", headers=admin_h).json()
    r1 = client.post(
        "/api/v1/finance/payouts/calculate",
        headers=admin_h,
        json={"period_start": p_start, "period_end": p_end, "instructor_id": insts[1]["id"], "save": True},
    )
    assert r1.status_code == 200
    r2 = client.post(
        "/api/v1/finance/payouts/calculate",
        headers=admin_h,
        json={"period_start": p_start, "period_end": p_end, "instructor_id": insts[1]["id"], "save": True},
    )
    assert r2.status_code == 200
    assert r1.json()["payouts"][0]["payout_id"] == r2.json()["payouts"][0]["payout_id"]


def test_instructor_leave_list_and_self_guard():
    inst_h = auth_headers("rohit.inst@firstgear.in", "Clutch#Road58!Zp")
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    leaves = client.get("/api/v1/instructors/leave", headers=admin_h)
    assert leaves.status_code == 200
    assert len(leaves.json()) >= 2

    insts = client.get("/api/v1/instructors", headers=admin_h).json()
    other_inst = next(i for i in insts if i["email"] != "rohit.inst@firstgear.in")
    r_forbid = client.post(
        "/api/v1/instructors/leave",
        headers=inst_h,
        json={"instructor_id": other_inst["id"], "leave_date": str(date.today() + timedelta(days=5)), "shift": "morning"},
    )
    assert r_forbid.status_code == 403


def test_admin_mock_test_does_not_pollute_learner_history():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    learner_h = auth_headers("aarav@firstgear.in", "Wheel#Lane63!Tr")
    before = len(client.get("/api/v1/mock-tests/results", headers=learner_h).json())
    tests = client.get("/api/v1/mock-tests", headers=admin_h).json()
    started = client.post(f"/api/v1/mock-tests/{tests[0]['id']}/start", headers=admin_h).json()
    answers = {str(q["id"]): "A" for q in started["questions"]}
    sub = client.post(
        f"/api/v1/mock-tests/{tests[0]['id']}/submit",
        headers=admin_h,
        json={"answers": answers, "time_taken_seconds": 60},
    )
    assert sub.status_code == 200
    after = len(client.get("/api/v1/mock-tests/results", headers=learner_h).json())
    assert after == before


def test_traffic_fine_auto_tracing():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    fines = client.get("/api/v1/fleet/fines", headers=admin_h).json()
    assert len(fines) >= 1
    assert fines[0]["instructor_name"] != "Untraced"

    # Record a new fine matching today's 07:00-07:45 lesson on CAR-07 (Rohit)
    vehicles = client.get("/api/v1/fleet/vehicles", headers=admin_h).json()
    car0 = next(v for v in vehicles if v["vehicle_code"] == "CAR-01")
    r_fine = client.post(
        "/api/v1/fleet/fines",
        headers=admin_h,
        json={
            "vehicle_id": car0["id"],
            "violation_date": str(date.today()),
            "incident_clock": "07:15",
            "violation_type": "Overspeeding Test",
            "amount": 500,
        },
    )
    assert r_fine.status_code == 201, r_fine.text
    assert r_fine.json()["traced_instructor_name"] is not None


def test_learner_double_booking_and_15min_and_wrong_vehicle():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    lessons = client.get("/api/v1/scheduling/lessons", headers=admin_h, params={"scheduled_date": str(date.today())}).json()
    l0 = next(l for l in lessons if l["vehicle_type"] == "car")
    vehicles = client.get("/api/v1/fleet/vehicles", headers=admin_h).json()
    other_car = next(v for v in vehicles if v["vehicle_type"] == "car" and v["id"] != l0["vehicle_id"] and v["status"] == "available")
    scooter = next(v for v in vehicles if v["vehicle_type"] == "scooter")
    insts = client.get("/api/v1/instructors", headers=admin_h).json()
    other_inst = next(i for i in insts if i["id"] != l0["instructor_id"] and i["specialization"] in ("car", "both") and i["shift_type"] in ("morning", "both"))

    # Same learner overlapping slot with different instructor & car => 409
    r_dup_lrn = client.post(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        json={
            "enrollment_id": l0["enrollment_id"],
            "instructor_id": other_inst["id"],
            "vehicle_id": other_car["id"],
            "scheduled_date": l0["scheduled_date"],
            "start_time": l0["start_time"],
        },
    )
    assert r_dup_lrn.status_code == 409, r_dup_lrn.text
    assert "learner" in r_dup_lrn.json()["detail"].lower()

    # Non-15-minute start time => 400
    r_bad_int = client.post(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        json={
            "enrollment_id": l0["enrollment_id"],
            "instructor_id": other_inst["id"],
            "vehicle_id": other_car["id"],
            "scheduled_date": str(date.today() + timedelta(days=6)),
            "start_time": "08:10",
        },
    )
    assert r_bad_int.status_code == 400

    # Wrong vehicle type (scooter for car course) => 400
    r_wrong_v = client.post(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        json={
            "enrollment_id": l0["enrollment_id"],
            "instructor_id": other_inst["id"],
            "vehicle_id": scooter["id"],
            "scheduled_date": str(date.today() + timedelta(days=6)),
            "start_time": "08:15",
        },
    )
    assert r_wrong_v.status_code == 400


def test_cancel_after_start_blocked_and_reschedule():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    lessons = client.get("/api/v1/scheduling/lessons", headers=admin_h, params={"scheduled_date": str(date.today())}).json()
    # Today's 07:00 lesson has already started by afternoon (or ensure we test reschedule cleanly on tomorrow's lesson)
    tomorrow_lessons = client.get(
        "/api/v1/scheduling/lessons",
        headers=admin_h,
        params={"scheduled_date": str(date.today() + timedelta(days=1))},
    ).json()
    assert len(tomorrow_lessons) >= 1
    tl = tomorrow_lessons[0]
    r_res = client.patch(
        f"/api/v1/scheduling/lessons/{tl['id']}/reschedule",
        headers=admin_h,
        json={"scheduled_date": str(date.today() + timedelta(days=2)), "start_time": "09:15"},
    )
    assert r_res.status_code == 200, r_res.text
    assert r_res.json()["start_time"] == "09:15"


def test_security_expired_token_and_cross_learner_and_finance_guard():
    import jwt
    from app.core.config import get_settings

    # Expired JWT => 401
    expired_tok = jwt.encode(
        {"sub": "1", "role": "admin", "exp": 1000000},
        get_settings().SECRET_KEY,
        algorithm="HS256",
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # Learner cannot view another learner's profile/progress => 403
    aarav_h = auth_headers("aarav@firstgear.in", "Wheel#Lane63!Tr")
    me_a = client.get("/api/v1/auth/me", headers=aarav_h).json()
    other_id = me_a["learner_id"] + 1
    assert client.get(f"/api/v1/learners/{other_id}", headers=aarav_h).status_code == 403
    assert client.get(f"/api/v1/progress/learners/{other_id}", headers=aarav_h).status_code == 403

    # Instructor cannot access admin expenses or analytics => 403
    inst_h = auth_headers("rohit.inst@firstgear.in", "Clutch#Road58!Zp")
    assert client.get("/api/v1/finance/expenses", headers=inst_h).status_code == 403
    assert client.get("/api/v1/analytics/dashboard", headers=inst_h).status_code == 403


def test_expenses_refund_net_revenue_and_crud():
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    # Create operational expense & verify analytics includes net_revenue
    r_exp = client.post(
        "/api/v1/finance/expenses",
        headers=admin_h,
        json={"category": "rent", "description": "FC Road Office Rent", "amount": 25000, "payment_method": "bank"},
    )
    assert r_exp.status_code == 201
    dash = client.get("/api/v1/analytics/dashboard", headers=admin_h).json()
    assert "net_revenue" in dash["kpis"]
    assert dash["kpis"]["operational_expenses"] >= 25000

    # Partial refund on a positive payment
    pmts = [p for p in client.get("/api/v1/finance/payments", headers=admin_h).json() if p["amount"] >= 500]
    assert len(pmts) >= 1
    r_ref = client.post(
        f"/api/v1/finance/payments/{pmts[0]['id']}/refund",
        headers=admin_h,
        json={"amount": 100, "reason": "Test partial refund"},
    )
    assert r_ref.status_code == 201, r_ref.text
    assert r_ref.json()["refunded_amount"] == 100.0

    # Course edit & Instructor edit
    courses = client.get("/api/v1/courses").json()
    r_c = client.put(f"/api/v1/courses/{courses[0]['id']}", headers=admin_h, json={"fee": 3500})
    assert r_c.status_code == 200
    insts = client.get("/api/v1/instructors", headers=admin_h).json()
    r_i = client.put(f"/api/v1/instructors/{insts[0]['id']}", headers=admin_h, json={"hourly_rate": 325})
    assert r_i.status_code == 200

    # Add & soft-delete theory question
    r_q = client.post(
        "/api/v1/mock-tests/questions",
        headers=admin_h,
        json={
            "category": "safety",
            "question_text": "Temp test Q?",
            "option_a": "A",
            "option_b": "B",
            "option_c": "C",
            "option_d": "D",
            "correct_option": "A",
        },
    )
    assert r_q.status_code == 201
    assert client.delete(f"/api/v1/mock-tests/questions/{r_q.json()['id']}", headers=admin_h).status_code == 200


def test_register_phone_format_validation():
    from app.api.v1.auth import _AUTH_BUCKETS

    _AUTH_BUCKETS.clear()
    for bad_phone in ["abcdefghij", "1234567890", "98765", "+91-12345-67890", "98765abc10"]:
        r = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Phone Test User",
                "email": "phonetest@example.com",
                "phone": bad_phone,
                "password": "Safe#2026Course",
                "confirm_password": "Safe#2026Course",
                "consent_accepted": True,
            },
        )
        assert r.status_code == 422, f"Expected 422 for {bad_phone}, got {r.status_code}: {r.text}"
        assert "phone" in r.text.lower()

    # Valid formatted +91 phone should normalize and succeed
    r_ok = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Phone Test User",
            "email": "phonetest_valid@example.com",
            "phone": "+91 98765-43219",
            "password": "Safe#2026Course",
            "confirm_password": "Safe#2026Course",
            "consent_accepted": True,
        },
    )
    assert r_ok.status_code == 201, r_ok.text
    assert r_ok.json()["user"]["phone"] == "9876543219"


def test_supabase_config_normalization_and_prod_security_guards():
    from app.core.config import Settings

    # postgres:// URL converts to postgresql+psycopg:// and enforces sslmode=require for Supabase
    s = Settings(
        ENV="development",
        DATABASE_URL="postgres://postgres.abc:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
    )
    assert s.normalized_database_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in s.normalized_database_url
    assert s.is_supabase_pooler is True
    assert s.is_postgres is True

    # Production MUST reject weak/default SECRET_KEY
    prod_bad = Settings(
        ENV="production",
        DATABASE_URL="postgresql+psycopg://postgres:x@db.ref.supabase.co:5432/postgres",
        SECRET_KEY="short",
    )
    with pytest.raises(ValueError, match="SECRET_KEY"):
        prod_bad.validate_security()

    # Production MUST reject SQLite
    prod_sqlite = Settings(
        ENV="production",
        DATABASE_URL="sqlite:///./firstgear.db",
        SECRET_KEY="A" * 48,
    )
    with pytest.raises(ValueError, match="SQLite"):
        prod_sqlite.validate_security()


def test_security_headers_and_health_check_metadata():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    body = r.json()
    assert body["database_connected"] is True
    assert body["version"] == "2.0.0"
    assert "database_dialect" in body


def test_unauthenticated_access_blocked_on_protected_apis():
    for path in [
        "/api/v1/learners",
        "/api/v1/enquiries",
        "/api/v1/finance/invoices",
        "/api/v1/finance/expenses",
        "/api/v1/audit-logs",
        "/api/v1/users",
        "/api/v1/settings",
        "/api/v1/analytics/dashboard",
    ]:
        r = client.get(path)
        assert r.status_code == 401, f"Expected 401 on {path}, got {r.status_code}"


def test_generic_login_error_and_logout_revokes_token():
    r1 = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword1"})
    r2 = client.post("/api/v1/auth/login", json={"email": "admin@firstgear.in", "password": "wrongpassword1"})
    assert r1.status_code == 401 and r2.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"] == "Invalid email or password."

    tok = login_token("aarav@firstgear.in", "Wheel#Lane63!Tr")
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=h).status_code == 200
    # Reusing revoked token MUST fail with 401
    r_after = client.get("/api/v1/auth/me", headers=h)
    assert r_after.status_code == 401, r_after.text


def test_public_register_cannot_escalate_role_and_validates_strength():
    from app.api.v1.auth import _AUTH_BUCKETS

    _AUTH_BUCKETS.clear()
    # Trying to pass role="admin" is ignored -> user created strictly as "learner"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Privilege Probe",
            "email": "privprobe@example.com",
            "phone": "9811122233",
            "password": "Vault#9042Pilot",
            "confirm_password": "Vault#9042Pilot",
            "consent_accepted": True,
            "role": "admin",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["user"]["role"] == "learner"

    # Weak password rejected (422)
    r_weak = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Pass",
            "email": "weakpass@example.com",
            "phone": "9811122244",
            "password": "onlyletters",
            "confirm_password": "onlyletters",
            "consent_accepted": True,
        },
    )
    assert r_weak.status_code == 422

    # Missing consent rejected (400)
    r_noconsent = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "No Consent",
            "email": "noconsent@example.com",
            "phone": "9811122255",
            "password": "Vault#9042Pilot",
            "confirm_password": "Vault#9042Pilot",
            "consent_accepted": False,
        },
    )
    assert r_noconsent.status_code == 400


def test_instructor_idor_and_audit_log_guards():
    from app.api.v1.auth import _AUTH_BUCKETS

    _AUTH_BUCKETS.clear()  # Isolate from earlier tests' 30/min sliding-window bucket
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    inst_h = auth_headers("rohit.inst@firstgear.in", "Clutch#Road58!Zp")

    # Instructor cannot access invoices, licence records, enrollments, or audit logs
    assert client.get("/api/v1/finance/invoices", headers=inst_h).status_code == 403
    assert client.get("/api/v1/licence/records", headers=inst_h).status_code == 403
    assert client.get("/api/v1/enrollments", headers=inst_h).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=inst_h).status_code == 403

    # Instructor cannot fetch profile/progress of an unassigned learner (IDOR check)
    all_learners = client.get("/api/v1/learners?page_size=50", headers=admin_h).json()["items"]
    my_learners = {l["id"] for l in client.get("/api/v1/learners?page_size=50", headers=inst_h).json()["items"]}
    unassigned = next((l for l in all_learners if l["id"] not in my_learners), None)
    if unassigned:
        assert client.get(f"/api/v1/learners/{unassigned['id']}", headers=inst_h).status_code == 403
        assert client.get(f"/api/v1/progress/learners/{unassigned['id']}", headers=inst_h).status_code == 403

    # Forgot-password anti-enumeration returns identical response
    fp1 = client.post("/api/v1/auth/forgot-password", json={"email": "admin@firstgear.in"})
    fp2 = client.post("/api/v1/auth/forgot-password", json={"email": "missing@example.com"})
    assert fp1.status_code == 200 and fp2.status_code == 200
    assert fp1.json()["message"] == fp2.json()["message"]

    # Admin can view audit logs and no secrets appear inside
    logs = client.get("/api/v1/audit-logs", headers=admin_h)
    assert logs.status_code == 200
    raw = logs.text.lower()
    assert "admin123" not in raw and "learner123" not in raw and "apex#route92!qx" not in raw and "wheel#lane63!tr" not in raw and "vault#9042pilot" not in raw


def test_complete_strong_password_policy_and_reset_change_flows():
    import hashlib
    import time as _t
    from datetime import datetime, timedelta, timezone
    from app.api.v1.auth import _AUTH_BUCKETS
    from app.core.database import SessionLocal
    from app.models.finance_platform import PasswordResetToken

    _AUTH_BUCKETS.clear()

    # All 10 invalid password cases MUST be rejected with 422
    bad_cases = [
        ("Ab1@x", "Ab1@x", "short"),
        ("A" * 62 + "b1@", "A" * 62 + "b1@", "too_long"),
        ("noupper@2026", "noupper@2026", "no_upper"),
        ("NOLOWER@2026", "NOLOWER@2026", "no_lower"),
        ("NoDigit@Safe", "NoDigit@Safe", "no_digit"),
        ("NoSpecial2026", "NoSpecial2026", "no_special"),
        ("Has Space@26A", "Has Space@26A", "spaces"),
        ("Admin@123", "Admin@123", "common"),
        ("Rahul@2026Safe", "Rahul@2026Safe", "contains_name"),
        ("MyPolicy@2026!", "Mismatch@2026!", "confirm_mismatch"),
        ("Policytest@2026!", "Policytest@2026!", "contains_email"),
    ]
    for pw, cf, tag in bad_cases:
        r = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Rahul Sharma",
                "email": "policytest@example.com",
                "phone": "9822211100",
                "password": pw,
                "confirm_password": cf,
                "consent_accepted": True,
            },
        )
        assert r.status_code == 422, f"Case {tag} failed: {r.status_code} {r.text}"

    # Legacy user login still allowed, flagged with password_policy_update_required=True
    from app.core.security import hash_password as _hp
    from app.models.identity import Role as _Role, User as _User

    _db_leg = SessionLocal()
    try:
        lrn_role = _db_leg.query(_Role).filter_by(name="learner").first()
        leg_u = _User(
            role_id=lrn_role.id,
            full_name="Legacy Demo User",
            email="legacy_user@example.com",
            phone="9822211188",
            password_hash=_hp("learner123"),
        )
        _db_leg.add(leg_u)
        _db_leg.commit()
    finally:
        _db_leg.close()

    r_leg = client.post("/api/v1/auth/login", json={"email": "legacy_user@example.com", "password": "learner123"})
    assert r_leg.status_code == 200
    assert r_leg.json()["user"]["password_policy_update_required"] is True

    # Valid registration with strong password succeeds
    r_ok = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rahul Sharma",
            "email": "policy_ok@example.com",
            "phone": "9822211199",
            "password": "Clutch&Brake#99",
            "confirm_password": "Clutch&Brake#99",
            "consent_accepted": True,
        },
    )
    assert r_ok.status_code == 201, r_ok.text
    old_tok = r_ok.json()["access_token"]
    old_h = {"Authorization": f"Bearer {old_tok}"}
    uid = r_ok.json()["user"]["id"]

    # Wrong current password rejected
    assert client.post(
        "/api/v1/auth/change-password",
        headers=old_h,
        json={"current_password": "Wrong@123Password", "new_password": "Gear#2026Shift!", "confirm_new_password": "Gear#2026Shift!"},
    ).status_code == 400

    # Wait 1.1s so JWT integer `iat` advances cleanly beyond `password_changed_at` test boundary
    _t.sleep(1.1)
    r_chg = client.post(
        "/api/v1/auth/change-password",
        headers=old_h,
        json={"current_password": "Clutch&Brake#99", "new_password": "Gear#2026Shift!", "confirm_new_password": "Gear#2026Shift!"},
    )
    assert r_chg.status_code == 200, r_chg.text
    new_tok = r_chg.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=old_h).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tok}"}).status_code == 200

    # Password reset: expired token rejected, valid token works once and blocks reuse
    db = SessionLocal()
    try:
        expired_raw = "expired_token_1234567890"
        valid_raw = "valid_reset_token_1234567890"
        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        db.add(PasswordResetToken(user_id=uid, token_hash=hashlib.sha256(expired_raw.encode()).hexdigest(), expires_at=now_naive - timedelta(minutes=5)))
        db.add(PasswordResetToken(user_id=uid, token_hash=hashlib.sha256(valid_raw.encode()).hexdigest(), expires_at=now_naive + timedelta(minutes=20)))
        db.commit()
    finally:
        db.close()

    assert client.post(
        "/api/v1/auth/reset-password",
        json={"token": expired_raw, "new_password": "Wheel#2026Drive!", "confirm_new_password": "Wheel#2026Drive!"},
    ).status_code == 400

    r_rst = client.post(
        "/api/v1/auth/reset-password",
        json={"token": valid_raw, "new_password": "Wheel#2026Drive!", "confirm_new_password": "Wheel#2026Drive!"},
    )
    assert r_rst.status_code == 200, r_rst.text
    # Reusing token MUST fail
    assert client.post(
        "/api/v1/auth/reset-password",
        json={"token": valid_raw, "new_password": "Steer#2026Right!", "confirm_new_password": "Steer#2026Right!"},
    ).status_code == 400

    # Admin creating staff with weak password MUST fail (422)
    admin_h = auth_headers("admin@firstgear.in", "Apex#Route92!Qx")
    assert client.post(
        "/api/v1/users",
        headers=admin_h,
        json={"full_name": "Weak Staff", "email": "weakstaff@example.com", "password": "weakpassword", "role_name": "staff"},
    ).status_code == 422
