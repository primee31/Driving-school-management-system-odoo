"""Optional private Supabase Storage client (server-side only via httpx).

Uses SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY strictly on the backend.
Never expose SUPABASE_SERVICE_ROLE_KEY to the frontend.
Falls back cleanly when Supabase Storage is not configured.
"""

from typing import Optional

import httpx

from app.core.config import get_settings

ALLOWED_MIME_TYPES = {"application/pdf", "image/jpeg", "image/png", "image/webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def is_supabase_storage_enabled() -> bool:
    s = get_settings()
    return bool(s.SUPABASE_URL.strip() and s.SUPABASE_SERVICE_ROLE_KEY.strip())


def _base_headers() -> dict[str, str]:
    s = get_settings()
    key = s.SUPABASE_SERVICE_ROLE_KEY.strip()
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
    }


def upload_private_document(object_path: str, content: bytes, content_type: str) -> str:
    """Upload validated bytes into the private Supabase Storage bucket."""
    if content_type not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported document MIME type: {content_type}")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Document exceeds the 5 MB upload limit.")
    s = get_settings()
    url = f"{s.SUPABASE_URL.rstrip('/')}/storage/v1/object/{s.SUPABASE_STORAGE_BUCKET}/{object_path.lstrip('/')}"
    headers = {**_base_headers(), "Content-Type": content_type, "x-upsert": "false"}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(url, headers=headers, content=content)
        resp.raise_for_status()
    return object_path.lstrip("/")


def create_signed_download_url(object_path: str, expires_in_seconds: int = 300) -> str:
    """Generate a short-lived signed download URL for an authorized user."""
    s = get_settings()
    url = f"{s.SUPABASE_URL.rstrip('/')}/storage/v1/object/sign/{s.SUPABASE_STORAGE_BUCKET}/{object_path.lstrip('/')}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, headers=_base_headers(), json={"expiresIn": int(expires_in_seconds)})
        resp.raise_for_status()
        signed_path = resp.json().get("signedURL", "")
    if not signed_path:
        raise RuntimeError("Supabase Storage did not return a signed URL.")
    return f"{s.SUPABASE_URL.rstrip('/')}/storage/v1{signed_path}"


def delete_private_document(object_path: str) -> Optional[bool]:
    s = get_settings()
    url = f"{s.SUPABASE_URL.rstrip('/')}/storage/v1/object/{s.SUPABASE_STORAGE_BUCKET}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.request("DELETE", url, headers=_base_headers(), json={"prefixes": [object_path.lstrip("/")]})
        resp.raise_for_status()
    return True
