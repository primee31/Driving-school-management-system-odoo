import hashlib
import re
import secrets
import time as _time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    bearer_scheme,
    create_access_token,
    decode_token,
    get_current_user,
    get_role_name,
    hash_password,
    require_roles,
    revoke_token_jti,
    verify_password,
    write_audit_log,
)
from app.models.finance_platform import AuditLog, PasswordResetToken, SystemSetting
from app.models.identity import Learner, Role, User
from app.services.passwords import (
    enforce_password_policy,
    meets_password_policy,
)

router = APIRouter(tags=["Auth & Settings"])

_AUTH_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_auth_rate_limit(request: Request) -> None:
    """Sliding-window per-IP rate limit for login/register/reset endpoints."""
    limit = get_settings().AUTH_RATE_LIMIT_PER_MIN
    if limit <= 0:
        return
    ip = request.client.host if request.client else "unknown"
    now = _time.monotonic()
    bucket = _AUTH_BUCKETS[ip]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please wait a minute and try again.",
        )
    bucket.append(now)


def _validate_indian_phone(v: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", (v or "").strip())
    if not re.fullmatch(r"(?:\+?91|0)?[6-9]\d{9}", cleaned):
        raise ValueError(
            "Invalid phone number format. Enter a valid 10-digit Indian mobile number (starting with 6-9), e.g. 9876543210 or +91 9876543210."
        )
    return cleaned[-10:]


def _validate_strong_password(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must include at least one letter and one number.")
    return v


def _hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterLearnerRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=8, max_length=20)
    password: str = Field(..., min_length=1, max_length=128)
    confirm_password: str = Field(..., min_length=1, max_length=128)
    consent_accepted: bool = True
    age: Optional[int] = Field(None, ge=16, le=90)
    vehicle_preference: str = "car"
    pickup_address: Optional[str] = None
    prefer_woman_instructor: bool = False
    has_existing_ll: bool = False

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_indian_phone(v)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_new_password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_new_password: str = Field(..., min_length=1, max_length=128)


class CreateStaffRequest(BaseModel):
    full_name: str
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=1, max_length=128)
    role_name: str = "staff"  # admin / staff

    @field_validator("phone")
    @classmethod
    def check_optional_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return _validate_indian_phone(v)


class SettingUpdateItem(BaseModel):
    key: str
    value: str


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": get_role_name(user),
        "is_active": user.is_active,
        "instructor_id": user.instructor_profile.id if user.instructor_profile else None,
        "learner_id": user.learner_profile.id if user.learner_profile else None,
        "parent_id": user.parent_profile.id if user.parent_profile else None,
        "linked_learner_id": user.parent_profile.learner_id if user.parent_profile else None,
        "parent_consent_granted": user.parent_profile.consent_granted if user.parent_profile else None,
    }


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _check_auth_rate_limit(request)
    email = payload.email.lower().strip()
    user = (
        db.query(User)
        .options(
            joinedload(User.role),
            joinedload(User.instructor_profile),
            joinedload(User.learner_profile),
            joinedload(User.parent_profile),
        )
        .filter(User.email == email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        write_audit_log(
            db,
            action="login_failed",
            user_email=email,
            resource="auth",
            request=request,
            details="Invalid credentials",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        write_audit_log(
            db,
            action="login_blocked_inactive",
            user_id=user.id,
            user_email=user.email,
            resource="auth",
            request=request,
        )
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact an administrator.")

    token = create_access_token(user.id, get_role_name(user))
    policy_update_required = not meets_password_policy(payload.password, email=user.email, full_name=user.full_name)
    write_audit_log(
        db,
        action="login_success",
        user_id=user.id,
        user_email=user.email,
        resource="auth",
        request=request,
        details=f"role={get_role_name(user)}",
    )
    user_data = _serialize_user(user)
    user_data["password_policy_update_required"] = policy_update_required
    return {"access_token": token, "token_type": "bearer", "user": user_data}


@router.post("/auth/logout")
def logout(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials:
        payload = decode_token(credentials.credentials)
        revoke_token_jti(db, payload, user_id=current_user.id)
    write_audit_log(
        db,
        action="logout",
        user_id=current_user.id,
        user_email=current_user.email,
        resource="auth",
        request=request,
    )
    return {"message": "Signed out and session invalidated."}


@router.post("/auth/register", status_code=201)
def register_learner(payload: RegisterLearnerRequest, request: Request, db: Session = Depends(get_db)):
    """Public self-registration is strictly restricted to LEARNER accounts only."""
    _check_auth_rate_limit(request)
    if not payload.consent_accepted:
        raise HTTPException(status_code=400, detail="You must accept the Privacy Policy and Terms to register.")

    email = payload.email.lower().strip()
    try:
        enforce_password_policy(
            payload.password,
            confirm_password=payload.confirm_password,
            email=email,
            full_name=payload.full_name,
            require_confirm=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Unable to complete registration. Email may already be in use.")
    if db.query(Learner).filter(Learner.phone == payload.phone).first():
        raise HTTPException(status_code=400, detail="A learner account with this phone number already exists.")

    role = db.query(Role).filter(Role.name == "learner").first()
    if not role:
        role = Role(name="learner", description="Registered driving school learner")
        db.add(role)
        db.flush()

    user = User(
        role_id=role.id,  # Always hardcoded to learner; never trusted from client
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    last_l = db.query(Learner).order_by(Learner.id.desc()).first()
    seq = (last_l.id + 1) if last_l else 1
    learner = Learner(
        user_id=user.id,
        learner_code=f"FG-L{seq:04d}",
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        age=payload.age,
        vehicle_preference=payload.vehicle_preference,
        pickup_address=payload.pickup_address,
        prefer_woman_instructor=payload.prefer_woman_instructor,
        has_existing_ll=payload.has_existing_ll,
    )
    db.add(learner)
    db.commit()
    db.refresh(user)
    write_audit_log(
        db,
        action="learner_registered",
        user_id=user.id,
        user_email=user.email,
        resource=f"learner:{learner.id}",
        request=request,
    )
    token = create_access_token(user.id, "learner")
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Always returns a generic response so email existence cannot be enumerated."""
    _check_auth_rate_limit(request)
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email, User.is_active == True).first()
    if user:
        raw_token = secrets.token_urlsafe(32)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=_hash_reset_token(raw_token),
                expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30),
            )
        )
        db.commit()
        write_audit_log(
            db,
            action="password_reset_requested",
            user_id=user.id,
            user_email=user.email,
            resource="auth",
            request=request,
        )
    # Generic message — never leaks whether account exists or exposes reset token publicly
    return {
        "message": "If an account exists for that email, a password reset link has been queued. Contact school administration if email delivery is not configured."
    }


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    _check_auth_rate_limit(request)
    tok_hash = _hash_reset_token(payload.token.strip())
    rec = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == tok_hash, PasswordResetToken.used_at == None)
        .first()
    )
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    if not rec or rec.expires_at < now_naive:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")
    user = db.query(User).filter(User.id == rec.user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid reset request.")

    try:
        enforce_password_policy(
            payload.new_password,
            confirm_password=payload.confirm_new_password,
            email=user.email,
            full_name=user.full_name,
            require_confirm=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    now_naive = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    user.password_hash = hash_password(payload.new_password)
    user.password_changed_at = now_naive
    rec.used_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    write_audit_log(
        db,
        action="password_reset_completed",
        user_id=user.id,
        user_email=user.email,
        resource="auth",
        request=request,
    )
    return {"message": "Password has been reset successfully. Please sign in with your new password."}


@router.get("/auth/me")
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if verify_password(payload.new_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="New password must be different from your current password.")
    try:
        enforce_password_policy(
            payload.new_password,
            confirm_password=payload.confirm_new_password,
            email=current_user.email,
            full_name=current_user.full_name,
            require_confirm=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    current_user.password_hash = hash_password(payload.new_password)
    current_user.password_changed_at = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
    db.commit()
    if credentials:
        revoke_token_jti(db, decode_token(credentials.credentials), user_id=current_user.id)
    write_audit_log(
        db,
        action="password_changed",
        user_id=current_user.id,
        user_email=current_user.email,
        resource="auth",
        request=request,
    )
    new_token = create_access_token(current_user.id, get_role_name(current_user))
    return {
        "message": "Password updated successfully. All previous sessions have been invalidated.",
        "access_token": new_token,
    }


@router.get("/audit-logs")
def list_audit_logs(
    action: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    rows = q.order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "user_email": r.user_email,
            "action": r.action,
            "resource": r.resource,
            "ip_address": r.ip_address,
            "details": r.details,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/users")
def list_users(
    role: Optional[str] = None,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User).options(
        joinedload(User.role),
        joinedload(User.instructor_profile),
        joinedload(User.learner_profile),
        joinedload(User.parent_profile),
    )
    if role:
        q = q.join(Role).filter(Role.name == role)
    return [_serialize_user(u) for u in q.order_by(User.id.desc()).all()]


@router.post("/users", status_code=201)
def create_staff_user(
    payload: CreateStaffRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.role_name not in ("admin", "staff"):
        raise HTTPException(status_code=400, detail="Only admin or staff users can be created here.")
    email = payload.email.lower().strip()
    try:
        enforce_password_policy(payload.password, email=email, full_name=payload.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered.")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Role not found.")
    user = User(
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    write_audit_log(
        db,
        action="admin_user_created",
        user_id=current_user.id,
        user_email=current_user.email,
        resource=f"user:{user.id}",
        request=request,
        details=f"created {email} role={payload.role_name}",
    )
    return _serialize_user(user)


@router.patch("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own admin account.")
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found.")
    u.is_active = not u.is_active
    db.commit()
    write_audit_log(
        db,
        action="user_active_toggled",
        user_id=current_user.id,
        user_email=current_user.email,
        resource=f"user:{u.id}",
        request=request,
        details=f"is_active={u.is_active}",
    )
    return {"id": u.id, "is_active": u.is_active}


@router.get("/settings")
def list_settings(
    _: User = Depends(require_roles("admin", "staff")),
    db: Session = Depends(get_db),
):
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    return [
        {"key": r.key, "value": r.value, "label": r.label, "description": r.description}
        for r in rows
    ]


@router.put("/settings")
def update_settings(
    items: list[SettingUpdateItem],
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    for item in items:
        row = db.query(SystemSetting).filter(SystemSetting.key == item.key).first()
        if row:
            row.value = str(item.value).strip()
    db.commit()
    write_audit_log(
        db,
        action="settings_updated",
        user_id=current_user.id,
        user_email=current_user.email,
        resource="system_settings",
        request=request,
        details=f"updated_keys={len(items)}",
    )
    return {"updated": len(items)}
