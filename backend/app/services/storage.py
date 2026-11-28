"""PDF object storage.

Production: Supabase Storage (private bucket, service-role key on the backend).
Local dev fallback: ./storage directory — NEVER used when Supabase is configured.
"""
import os
import uuid
from pathlib import Path

from app.config import settings

_client = None


def _supabase():
    global _client
    if _client is None:
        from supabase import create_client
        _client = create_client(settings.supabase_url, settings.supabase_service_key)
    return _client


def use_supabase() -> bool:
    return bool(settings.supabase_url and settings.supabase_service_key)


def save_pdf(data: bytes, original_filename: str) -> str:
    """Persist PDF bytes, return the storage path to keep in the DB."""
    ext = Path(original_filename).suffix.lower() or ".pdf"
    object_name = f"{uuid.uuid4().hex}{ext}"

    if use_supabase():
        client = _supabase()
        client.storage.from_(settings.supabase_bucket).upload(
            object_name, data,
            file_options={"content-type": "application/pdf", "upsert": "false"},
        )
        return f"supabase:{settings.supabase_bucket}/{object_name}"

    # Dev-only fallback
    dest_dir = Path(settings.storage_local_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / object_name
    dest.write_bytes(data)
    return f"local:{object_name}"


def read_pdf(storage_path: str) -> bytes:
    if storage_path.startswith("supabase:"):
        _, rest = storage_path.split(":", 1)
        bucket, object_name = rest.split("/", 1)
        client = _supabase()
        return client.storage.from_(bucket).download(object_name)
    if storage_path.startswith("local:"):
        object_name = storage_path.split(":", 1)[1]
        # Guard against path traversal
        object_name = Path(object_name).name
        return (Path(settings.storage_local_dir) / object_name).read_bytes()
    raise ValueError("Unknown storage path scheme")
