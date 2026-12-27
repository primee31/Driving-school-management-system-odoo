from decimal import Decimal
from typing import Dict

from sqlalchemy.orm import Session

from app.models.finance_platform import Notification, SystemSetting
from app.models.identity import Role, User

DEFAULT_SETTINGS: Dict[str, tuple[str, str, str]] = {
    "extra_lesson_fee": ("450", "Extra Lesson Fee (₹)", "Default charge per extra driving lesson after course balance"),
    "late_cancel_hours": ("3", "Late Cancellation Window (hours)", "Cancellations inside this window deduct 1 lesson"),
    "school_open_hour": ("6", "Opening Hour (24h)", "First lesson start hour (06:00)"),
    "school_close_hour": ("20", "Closing Hour (24h)", "Last lesson end hour (20:00)"),
    "gst_enabled": ("true", "Enable GST on School Fees", "Apply configurable GST to school fee components (not govt fees)"),
    "gst_rate": ("18", "GST Rate (%)", "Configurable GST percentage applied to taxable school fees"),
    "govt_ll_fee": ("0", "Default Govt LL Fee (₹)", "Pass-through government fee (configure per current MH RTO tariff)"),
    "govt_dl_fee": ("0", "Default Govt DL Fee (₹)", "Pass-through government fee (configure per current MH RTO tariff)"),
    "ll_test_wait_days": ("30", "LL to DL Test Wait (days)", "Minimum mandatory wait after Learner's Licence issue"),
    "ll_validity_months": ("6", "LL Validity (months)", "Learner's Licence validity window"),
    "ll_expiry_alert_days": ("30", "LL Expiry Alert Lead (days)", "Show warning alert before LL expires"),
    "reminder_hours_before": ("24", "Lesson Reminder Lead (hours)", "Send reminder notification before lesson"),
    "school_name": ("FirstGear Driving School", "School Name", "Shown on invoices and reports"),
    "school_address": ("FC Road, Shivajinagar, Pune, Maharashtra 411004", "School Address", "Invoice & report header"),
    "school_phone": ("+91 20 2565 4400", "School Phone", "Contact phone on invoices"),
    "school_gstin": ("CONFIG-YOUR-GSTIN", "School GSTIN", "Configure real GSTIN before live billing"),
}


def ensure_default_settings(db: Session) -> None:
    existing = {s.key for s in db.query(SystemSetting).all()}
    added = False
    for key, (val, label, desc) in DEFAULT_SETTINGS.items():
        if key not in existing:
            db.add(SystemSetting(key=key, value=val, label=label, description=desc))
            added = True
    if added:
        db.commit()


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row:
        return row.value
    if key in DEFAULT_SETTINGS:
        return DEFAULT_SETTINGS[key][0]
    return default


def get_setting_int(db: Session, key: str, default: int = 0) -> int:
    try:
        return int(float(get_setting(db, key, str(default))))
    except Exception:
        return default


def get_setting_decimal(db: Session, key: str, default: str = "0") -> Decimal:
    try:
        return Decimal(get_setting(db, key, default))
    except Exception:
        return Decimal(default)


def get_setting_bool(db: Session, key: str, default: bool = False) -> bool:
    val = get_setting(db, key, "true" if default else "false").strip().lower()
    return val in ("true", "1", "yes", "on")


def notify_user(db: Session, user_id: int | None, notif_type: str, title: str, message: str) -> None:
    if not user_id:
        return
    db.add(
        Notification(
            user_id=user_id,
            notif_type=notif_type,
            title=title,
            message=message,
            is_read=False,
        )
    )


def notify_roles(db: Session, role_names: list[str], notif_type: str, title: str, message: str) -> None:
    users = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(Role.name.in_(role_names), User.is_active == True)
        .all()
    )
    for u in users:
        notify_user(db, u.id, notif_type, title, message)
