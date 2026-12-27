"""Centralized strong password validation & compliant password generation service."""

import hmac
import re
import secrets
import string
from typing import Optional

MIN_LENGTH = 8
MAX_LENGTH = 64

# Common / compromised / weak patterns (stored normalized lowercase)
COMMON_PASSWORDS = {
    "password", "password1", "password123", "password@1", "password@123",
    "p@ssw0rd", "p@ssword", "p@ssword1", "pass@123", "pass@1234",
    "12345678", "123456789", "1234567890", "qwerty123", "qwerty@1",
    "qwerty@123", "admin123", "admin@123", "admin@1234", "welcome1",
    "welcome@1", "welcome@123", "letmein1", "letmein@1", "abc12345",
    "abc@1234", "iloveyou", "iloveyou@1", "monkey123", "dragon123",
    "master@1", "trustno1", "sunshine1", "football1", "princess1",
    "firstgear1", "firstgear@1", "firstgear@123", "drive123", "driving123",
    "india123", "india@123", "pune1234", "pune@123", "test1234",
    "test@123", "user@123", "staff123", "staff@123", "learner123",
    "learner@123", "parent123", "parent@123", "instructor123",
    "changeme1", "changeme@1", "default@1", "login@123", "root@123",
}


def validate_password_policy(
    password: str,
    confirm_password: Optional[str] = None,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    require_confirm: bool = False,
) -> list[str]:
    """Validate a new password against all mandatory FirstGear rules.

    Returns a list of clear error strings (empty list == valid).
    """
    errors: list[str] = []
    if not isinstance(password, str) or not password:
        return ["Password is required."]

    if len(password) < MIN_LENGTH:
        errors.append(f"Password must be at least {MIN_LENGTH} characters long.")
    if len(password) > MAX_LENGTH:
        errors.append(f"Password must not exceed {MAX_LENGTH} characters.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must include at least one uppercase letter (A-Z).")
    if not re.search(r"[a-z]", password):
        errors.append("Password must include at least one lowercase letter (a-z).")
    if not re.search(r"\d", password):
        errors.append("Password must include at least one number (0-9).")
    if not re.search(r"[^A-Za-z0-9\s]", password):
        errors.append("Password must include at least one special character (e.g. @, #, $, %, !, &, *).")
    if re.search(r"\s", password):
        errors.append("Password must not contain any spaces.")

    pw_lower = password.lower()
    if pw_lower in COMMON_PASSWORDS:
        errors.append("This password is too common or compromised. Choose a stronger password.")

    if email:
        email_clean = email.strip().lower()
        local_part = email_clean.split("@")[0] if "@" in email_clean else email_clean
        if (email_clean and email_clean in pw_lower) or (len(local_part) >= 3 and local_part in pw_lower):
            errors.append("Password must not contain your email address.")

    if full_name:
        tokens = [t.lower() for t in re.split(r"[\s._-]+", full_name.strip()) if len(t) >= 3]
        for tok in tokens:
            if tok in pw_lower:
                errors.append("Password must not contain your name.")
                break

    if require_confirm:
        if confirm_password is None:
            errors.append("Password confirmation is required.")
        elif not hmac.compare_digest(password.encode("utf-8"), str(confirm_password).encode("utf-8")):
            errors.append("Password and confirm password do not match.")
    elif confirm_password is not None:
        if not hmac.compare_digest(password.encode("utf-8"), str(confirm_password).encode("utf-8")):
            errors.append("Password and confirm password do not match.")

    return errors


def enforce_password_policy(
    password: str,
    confirm_password: Optional[str] = None,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    require_confirm: bool = False,
) -> str:
    """Raise ValueError with a readable message if password violates policy."""
    errors = validate_password_policy(
        password=password,
        confirm_password=confirm_password,
        email=email,
        full_name=full_name,
        require_confirm=require_confirm,
    )
    if errors:
        raise ValueError(" ".join(errors))
    return password


def meets_password_policy(password: str, email: Optional[str] = None, full_name: Optional[str] = None) -> bool:
    return len(validate_password_policy(password=password, email=email, full_name=full_name)) == 0


def generate_compliant_password(length: int = 16) -> str:
    """Generate a cryptographically random password satisfying every policy rule."""
    specials = "@#$%!&*"
    chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(specials),
    ]
    pool = string.ascii_letters + string.digits + specials
    chars.extend(secrets.choice(pool) for _ in range(max(length, 12) - 4))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
