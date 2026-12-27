"""Create a real Administrator account in the active database (ZERO demo data).

Usage (from backend/):
    .venv\\Scripts\\python.exe -m scripts.create_admin

Prompts interactively for name, email, Indian phone, and strong password
(input is hidden with getpass). Enforces the full FirstGear password policy
and never stores or prints plaintext passwords.
"""

import getpass
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal
from app.core.security import hash_password, write_audit_log
from app.models.identity import Role, User
from app.services.common import ensure_default_settings
from app.services.passwords import enforce_password_policy

DEFAULT_ROLES = [
    ("admin", "Owner / Administrator with full access"),
    ("staff", "Office staff handling enquiries, admissions, billing & RTO"),
    ("instructor", "Driving instructor managing schedule and learner progress"),
    ("learner", "Enrolled student"),
    ("parent", "Linked parent/guardian with consent-gated read-only view"),
]


def _normalize_indian_phone(raw: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", (raw or "").strip())
    if not re.fullmatch(r"(?:\+?91|0)?[6-9]\d{9}", cleaned):
        raise ValueError(
            "Invalid phone number. Enter a valid 10-digit Indian mobile number (starting with 6-9)."
        )
    return cleaned[-10:]


def create_admin(full_name: str, email: str, phone: str, password: str, confirm_password: str) -> dict:
    name = (full_name or "").strip()
    if len(name) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    email_clean = (email or "").strip().lower()
    if "@" not in email_clean or "." not in email_clean.split("@")[-1]:
        raise ValueError("Enter a valid email address.")
    phone_clean = _normalize_indian_phone(phone)
    enforce_password_policy(
        password=password,
        confirm_password=confirm_password,
        email=email_clean,
        full_name=name,
        require_confirm=True,
    )

    db = SessionLocal()
    try:
        ensure_default_settings(db)
        for rname, rdesc in DEFAULT_ROLES:
            if not db.query(Role).filter(Role.name == rname).first():
                db.add(Role(name=rname, description=rdesc))
        db.flush()

        if db.query(User).filter(User.email == email_clean).first():
            raise ValueError(f"An account with email '{email_clean}' already exists.")

        admin_role = db.query(Role).filter(Role.name == "admin").first()
        user = User(
            role_id=admin_role.id,
            full_name=name,
            email=email_clean,
            phone=phone_clean,
            password_hash=hash_password(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        user_info = {"id": user.id, "full_name": user.full_name, "email": user.email}
        write_audit_log(
            db,
            action="admin_account_created",
            user_id=user_info["id"],
            user_email=user_info["email"],
            resource=f"user:{user_info['id']}",
            details="Created real admin account via scripts.create_admin (no demo data).",
        )
        return user_info
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> int:
    print("=== FirstGear — Create Real Admin Account (No Demo Data) ===\n")
    try:
        full_name = input("Full Name        : ").strip()
        email = input("Email Address    : ").strip()
        phone = input("Indian Phone     : ").strip()
        password = getpass.getpass("Password         : ")
        confirm = getpass.getpass("Confirm Password : ")
        user = create_admin(full_name, email, phone, password, confirm)
        print(f"\nSUCCESS: Admin account created for {user['full_name']} ({user['email']}) [id={user['id']}].")
        print("You can now sign in and add real staff, instructors, vehicles, and learners.")
        return 0
    except Exception as exc:
        print(f"\nERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
