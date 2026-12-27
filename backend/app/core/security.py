import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, role_name: str, expires_minutes: Optional[int] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role_name,
        "jti": uuid.uuid4().hex,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def revoke_token_jti(db: Session, payload: dict, user_id: Optional[int] = None) -> None:
    from app.models.finance_platform import RevokedToken

    jti = payload.get("jti")
    if not jti:
        return
    exp_ts = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc).replace(tzinfo=None)
        if exp_ts
        else datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=12)
    )
    existing = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if not existing:
        db.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))
        db.commit()


def write_audit_log(
    db: Session,
    action: str,
    user_id: Optional[int] = None,
    user_email: Optional[str] = None,
    resource: Optional[str] = None,
    request: Optional[Request] = None,
    details: Optional[str] = None,
) -> None:
    """Record security-sensitive action. Never pass passwords, tokens, or doc contents."""
    from app.models.finance_platform import AuditLog

    ip = request.client.host if request and request.client else None
    safe_details = (details or "")[:500] or None
    try:
        db.add(
            AuditLog(
                user_id=user_id,
                user_email=(user_email or "")[:160] or None,
                action=action[:64],
                resource=(resource or "")[:120] or None,
                ip_address=(ip or "")[:64] or None,
                details=safe_details,
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    from app.models.finance_platform import RevokedToken
    from app.models.identity import User

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(credentials.credentials)
    jti = payload.get("jti")
    if jti:
        revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
        if revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been logged out. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    try:
        user_id = int(payload.get("sub"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = (
        db.query(User)
        .options(
            joinedload(User.role),
            joinedload(User.instructor_profile),
            joinedload(User.learner_profile),
            joinedload(User.parent_profile),
        )
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated",
        )
    # Invalidate sessions issued BEFORE the most recent password change or reset
    if user.password_changed_at is not None:
        iat_ts = payload.get("iat")
        if iat_ts is not None:
            iat_dt = datetime.fromtimestamp(iat_ts, tz=timezone.utc).replace(tzinfo=None)
            changed_dt = (
                user.password_changed_at.replace(tzinfo=None)
                if user.password_changed_at.tzinfo
                else user.password_changed_at
            ).replace(microsecond=0)
            if iat_dt < changed_dt:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session expired due to password change. Please sign in again.",
                    headers={"WWW-Authenticate": "Bearer"},
                )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _guard(current_user=Depends(get_current_user)):
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {', '.join(allowed_roles)}",
            )
        return current_user

    return _guard


def get_role_name(user) -> str:
    return user.role.name if user and user.role else ""


def check_parent_consent_for_learner(db: Session, user, learner_id: int) -> None:
    """Ensure a parent user is linked to the learner AND has consent_granted=True."""
    from app.models.identity import Parent

    parent = (
        db.query(Parent)
        .filter(Parent.user_id == user.id, Parent.learner_id == learner_id)
        .first()
    )
    if not parent:
        raise HTTPException(status_code=403, detail="You are not linked to this learner.")
    if not parent.consent_granted:
        raise HTTPException(
            status_code=403,
            detail="Learner consent has not been granted for parent access yet.",
        )
