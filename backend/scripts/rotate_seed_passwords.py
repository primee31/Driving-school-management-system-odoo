"""Rotate existing seeded accounts in the active database to strong, policy-compliant passwords.

Run from backend/ directory:
    .venv\\Scripts\\python.exe -m scripts.rotate_seed_passwords

- Only rotates known seeded accounts (admin, 2 staff, 10 instructors, 20 learners, 2 parents).
- Leaves manually registered learner accounts untouched.
- Enforces the full FirstGear password policy before hashing.
- Sets password_changed_at to immediately invalidate old weak-password JWT sessions.
- Writes an audit log entry without recording any password values.
"""

from datetime import datetime, timezone
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.finance_platform import AuditLog
from app.models.identity import Role, User
from app.services.passwords import enforce_password_policy
from scripts.seed import get_seed_passwords

SEEDED_EMAILS_BY_ROLE = {
    "admin": ["admin@firstgear.in"],
    "staff": ["staff@firstgear.in", "rohan.staff@firstgear.in"],
    "instructor": [
        "rohit.inst@firstgear.in",
        "priya.inst@firstgear.in",
        "suresh.inst@firstgear.in",
        "anjali.inst@firstgear.in",
        "deepak.inst@firstgear.in",
        "mahesh.inst@firstgear.in",
        "kavita.inst@firstgear.in",
        "ganesh.inst@firstgear.in",
        "sandeep.inst@firstgear.in",
        "nikhil.inst@firstgear.in",
    ],
    "learner": [
        "aarav@firstgear.in",
        "meera@firstgear.in",
        "rohan.g@firstgear.in",
        "sneha.p@firstgear.in",
        "siddharth@firstgear.in",
        "tanvi@firstgear.in",
        "aditya@firstgear.in",
        "pooja@firstgear.in",
        "omkar@firstgear.in",
        "neha@firstgear.in",
        "pranav@firstgear.in",
        "ishita@firstgear.in",
        "karan@firstgear.in",
        "divya@firstgear.in",
        "harshad@firstgear.in",
        "riya@firstgear.in",
        "varun@firstgear.in",
        "shruti@firstgear.in",
        "tejas@firstgear.in",
        "ananya@firstgear.in",
    ],
    "parent": ["rajesh.parent@firstgear.in", "sunita.parent@firstgear.in"],
}


def rotate_all() -> None:
    pw_map = get_seed_passwords()
    now_naive = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    db = SessionLocal()
    updated = 0
    try:
        role_by_id = {r.id: r.name for r in db.query(Role).all()}
        for role_name, emails in SEEDED_EMAILS_BY_ROLE.items():
            new_pw = pw_map[role_name]
            users = db.query(User).filter(User.email.in_(emails)).all()
            for u in users:
                if role_by_id.get(u.role_id) != role_name:
                    continue
                enforce_password_policy(new_pw, email=u.email, full_name=u.full_name)
                u.password_hash = hash_password(new_pw)
                u.password_changed_at = now_naive
                updated += 1

        db.add(
            AuditLog(
                user_id=None,
                user_email=None,
                action="password_policy_rotation",
                resource="user",
                ip_address="local-script",
                details=f"Rotated {updated} seeded account(s) to policy-compliant strong passwords and invalidated prior sessions.",
            )
        )
        db.commit()
        print(f"Successfully rotated {updated} seeded accounts. All prior JWT sessions invalidated.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    rotate_all()
