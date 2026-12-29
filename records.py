"""Secure local storage & access control for MY RECORDS personal health documents.

Security guarantees:
- Only authenticated owners can list, download, or delete their own uploaded documents.
- Allowed extensions and max file size strictly enforced.
- Stored filenames are randomized UUIDs (original name sanitized and kept in DB metadata only).
- Path traversal is explicitly prevented with Path.resolve().relative_to(UPLOADS_DIR).
- Never automatically interprets lab results or diagnoses diseases.
"""

import mimetypes
import re
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    DOCUMENT_CATEGORIES,
    MAX_UPLOAD_MB,
    UPLOADS_DIR,
)
from database.db import get_db
from database.models import UserDocuments

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\- ]+")
_MAGIC_SIGNATURES = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}


def _sanitize_original_filename(name: str) -> str:
    base = Path(name or "document").name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip()
    return (cleaned or "document")[:200]


def _resolve_safe_path(stored_filename: str) -> Path:
    base_dir = UPLOADS_DIR.resolve()
    target = (base_dir / stored_filename).resolve()
    # Raises ValueError if target escapes UPLOADS_DIR
    target.relative_to(base_dir)
    return target


def _matches_magic_bytes(ext: str, content: bytes) -> bool:
    sigs = _MAGIC_SIGNATURES.get(ext)
    if not sigs:
        # For .txt verify it decodes cleanly as UTF-8
        try:
            content[:2048].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return any(content.startswith(sig) for sig in sigs)


def save_user_document(
    user_id: int,
    original_filename: str,
    file_bytes: bytes,
    category: str = "Personal Health Record",
    notes: str = "",
) -> Tuple[bool, str]:
    if not user_id:
        return False, "Authentication required to upload documents."
    if not file_bytes:
        return False, "Uploaded file is empty."

    max_bytes = MAX_UPLOAD_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        return False, f"File exceeds the {MAX_UPLOAD_MB} MB upload limit."

    safe_orig = _sanitize_original_filename(original_filename)
    ext = Path(safe_orig).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed_txt = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        return False, f"Unsupported file type. Allowed formats: {allowed_txt}."

    if not _matches_magic_bytes(ext, file_bytes):
        return False, "File content does not match the declared file extension."

    clean_cat = category if category in DOCUMENT_CATEGORIES else "Personal Health Record"
    stored_name = f"u{int(user_id)}_{uuid.uuid4().hex}{ext}"
    mime_type = mimetypes.guess_type(safe_orig)[0] or "application/octet-stream"

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = _resolve_safe_path(stored_name)
    dest.write_bytes(file_bytes)

    try:
        with get_db() as db:
            db.add(
                UserDocuments(
                    user_id=user_id,
                    original_filename=safe_orig,
                    stored_filename=stored_name,
                    mime_type=mime_type,
                    file_size_bytes=len(file_bytes),
                    category=clean_cat,
                    notes=(notes or "").strip()[:300] or None,
                )
            )
    except Exception:
        dest.unlink(missing_ok=True)
        return False, "Unable to save document metadata to the database."

    return True, f"Document '{safe_orig}' uploaded securely to your private records."


def list_user_documents(user_id: int) -> List[UserDocuments]:
    with get_db() as db:
        return (
            db.query(UserDocuments)
            .filter(UserDocuments.user_id == user_id)
            .order_by(UserDocuments.uploaded_at.desc())
            .all()
        )


def read_user_document_bytes(doc_id: int, user_id: int) -> Optional[Tuple[str, str, bytes]]:
    """Read a document ONLY if it belongs to the requesting user_id."""
    with get_db() as db:
        doc = (
            db.query(UserDocuments)
            .filter(UserDocuments.id == doc_id, UserDocuments.user_id == user_id)
            .first()
        )
        if not doc:
            return None
        orig_name = doc.original_filename
        mime = doc.mime_type
        stored = doc.stored_filename

    try:
        path = _resolve_safe_path(stored)
    except ValueError:
        return None
    if not path.exists():
        return None
    return orig_name, mime, path.read_bytes()


def delete_user_document(doc_id: int, user_id: int) -> Tuple[bool, str]:
    """Delete a document and its file on disk ONLY if owned by user_id."""
    with get_db() as db:
        doc = (
            db.query(UserDocuments)
            .filter(UserDocuments.id == doc_id, UserDocuments.user_id == user_id)
            .first()
        )
        if not doc:
            return False, "Document not found or access denied."
        stored = doc.stored_filename
        orig_name = doc.original_filename
        db.delete(doc)

    try:
        path = _resolve_safe_path(stored)
        path.unlink(missing_ok=True)
    except ValueError:
        pass
    return True, f"Removed '{orig_name}' from your records."
