"""Google Classroom & Drive integration (Phase 5 Extra B).

Lists courses, downloads PDF/PPTX/Google Docs/Slides course materials, and ingests them
into ChromaDB via retrieval_adapter.ingest() so Study Chat and AI Tutor can answer doubts.
"""

from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Any, Optional

from adaptive import retrieval_adapter

SCOPES = [
    "https://www.googleapis.com/auth/classroom.courses.readonly",
    "https://www.googleapis.com/auth/classroom.courseworkmaterials.readonly",
    "https://www.googleapis.com/auth/classroom.announcements.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

CREDENTIALS_PATH = Path("credentials.json")
TOKEN_PATH = Path("token.json")
DOWNLOAD_DIR = Path("data/classroom")

SUPPORTED_EXTS = {".pdf", ".pptx", ".docx"}
GOOGLE_EXPORT_MIME = {
    "application/vnd.google-apps.document": ("application/pdf", ".pdf"),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
}


class ClassroomError(RuntimeError):
    """Raised when Google Classroom OAuth or API access fails."""


def has_credentials() -> bool:
    return CREDENTIALS_PATH.exists()


def is_connected() -> bool:
    return TOKEN_PATH.exists()


def _safe_name(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]+', "_", name).strip() or "course_file"


def get_authorization_url(redirect_uri: str = "http://localhost:8501/") -> str:
    """Return the Google OAuth URL for in-browser sign-in (works reliably from Streamlit)."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CREDENTIALS_PATH.exists():
        raise ClassroomError("credentials.json not found in project root.")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CREDENTIALS_PATH), SCOPES, redirect_uri=redirect_uri, autogenerate_code_verifier=False
    )
    auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    return auth_url


def finish_auth_with_code(code: str, redirect_uri: str = "http://localhost:8501/") -> None:
    """Exchange the OAuth authorization code from query params and save token.json."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CREDENTIALS_PATH.exists():
        raise ClassroomError("credentials.json not found in project root.")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CREDENTIALS_PATH), SCOPES, redirect_uri=redirect_uri, autogenerate_code_verifier=False
    )
    flow.fetch_token(code=code)
    TOKEN_PATH.write_text(flow.credentials.to_json(), encoding="utf-8")


def get_credentials():
    """Load cached OAuth token or run local OAuth flow using credentials.json."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise ClassroomError(
            "Google Classroom libraries are missing. Run: pip install google-api-python-client google-auth-oauthlib"
        ) from exc

    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_PATH.exists():
                raise ClassroomError(
                    "credentials.json not found in project root. Download Desktop OAuth credentials from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
            creds = flow.run_local_server(port=0, timeout_seconds=60, open_browser=True)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _build_services():
    from googleapiclient.discovery import build

    creds = get_credentials()
    classroom_svc = build("classroom", "v1", credentials=creds)
    drive_svc = build("drive", "v3", credentials=creds)
    return classroom_svc, drive_svc


def list_courses() -> list[dict[str, str]]:
    """Return active Google Classroom courses for the signed-in user."""
    try:
        classroom_svc, _ = _build_services()
        resp = classroom_svc.courses().list(courseStates=["ACTIVE"], pageSize=30).execute()
        courses = resp.get("courses", [])
        return [
            {
                "id": str(c.get("id", "")),
                "name": str(c.get("name", "Untitled Course")),
                "section": str(c.get("section", "")),
            }
            for c in courses
        ]
    except ClassroomError:
        raise
    except Exception as exc:
        raise ClassroomError(f"Failed to list Google Classroom courses: {exc}") from exc


def list_course_materials(course_id: str) -> list[dict[str, str]]:
    """Collect Drive file attachments from courseWorkMaterials and announcements."""
    try:
        classroom_svc, _ = _build_services()
        items: list[dict[str, str]] = []
        seen_ids: set[str] = set()

        def _extract_materials(material_list: list[dict[str, Any]], parent_title: str) -> None:
            for m in material_list or []:
                drive_box = m.get("driveFile") or {}
                df = drive_box.get("driveFile") or drive_box
                fid = str(df.get("id") or "")
                title = str(df.get("title") or parent_title or "material")
                if fid and fid not in seen_ids:
                    seen_ids.add(fid)
                    items.append({"file_id": fid, "title": title, "topic": parent_title})

        cw_resp = classroom_svc.courses().courseWorkMaterials().list(courseId=course_id, pageSize=50).execute()
        for mat in cw_resp.get("courseWorkMaterial", []):
            _extract_materials(mat.get("materials", []), str(mat.get("title", "Course Material")))

        ann_resp = classroom_svc.courses().announcements().list(courseId=course_id, pageSize=30).execute()
        for ann in ann_resp.get("announcements", []):
            _extract_materials(ann.get("materials", []), str(ann.get("text", "Announcement"))[:60])

        return items
    except ClassroomError:
        raise
    except Exception as exc:
        raise ClassroomError(f"Failed to fetch course materials: {exc}") from exc


def _download_drive_file(drive_svc, file_id: str, fallback_title: str, dest_dir: Path) -> Optional[Path]:
    from googleapiclient.http import MediaIoBaseDownload

    meta = drive_svc.files().get(fileId=file_id, fields="id,name,mimeType").execute()
    mime = str(meta.get("mimeType", ""))
    orig_name = _safe_name(str(meta.get("name") or fallback_title))

    if mime in GOOGLE_EXPORT_MIME:
        export_mime, ext = GOOGLE_EXPORT_MIME[mime]
        if not orig_name.lower().endswith(ext):
            orig_name += ext
        request = drive_svc.files().export_media(fileId=file_id, mimeType=export_mime)
    else:
        ext = Path(orig_name).suffix.lower()
        if ext not in SUPPORTED_EXTS:
            return None
        request = drive_svc.files().get_media(fileId=file_id)

    dest_dir.mkdir(parents=True, exist_ok=True)
    out_path = dest_dir / orig_name
    fh = io.FileIO(str(out_path), "wb")
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    fh.close()
    return out_path


def _read_docx_text(docx_path: Path) -> str:
    """Extract plain text from a .docx file using built-in zipfile + XML."""
    import xml.etree.ElementTree as ET
    import zipfile

    with zipfile.ZipFile(str(docx_path)) as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
            if texts:
                paragraphs.append("".join(texts))
    return "\n".join(paragraphs).strip()


def import_selected_materials(course_name: str, selected_materials: list[dict[str, str]]) -> dict[str, Any]:
    """Download and ingest only the user-selected files from a Google Classroom course."""
    if not selected_materials:
        return {"imported": [], "skipped": 0, "total_chunks": 0, "message": "No files selected to import."}

    _, drive_svc = _build_services()
    course_dir = DOWNLOAD_DIR / _safe_name(course_name)
    imported: list[dict[str, Any]] = []
    skipped = 0
    total_chunks = 0

    for item in selected_materials:
        try:
            local_path = _download_drive_file(drive_svc, item["file_id"], item["title"], course_dir)
            if local_path is None:
                skipped += 1
                continue
            source_label = f"[{course_name}] {local_path.name}"
            if local_path.suffix.lower() == ".docx":
                docx_text = _read_docx_text(local_path)
                res = retrieval_adapter.ingest(docx_text, source=source_label) if docx_text else {"status": "error"}
            else:
                res = retrieval_adapter.ingest(str(local_path), source=source_label)
            if res.get("status") == "ok":
                saved = int(res.get("saved_chunks", 0))
                total_chunks += saved
                imported.append({"file": local_path.name, "chunks": saved})
            else:
                skipped += 1
        except Exception:
            skipped += 1

    return {
        "imported": imported,
        "skipped": skipped,
        "total_chunks": total_chunks,
        "message": f"Imported {len(imported)} selected file(s) ({total_chunks} chunks) from '{course_name}'.",
    }


def import_course_materials(course_id: str, course_name: str) -> dict[str, Any]:
    """Download supported materials for a course and ingest them into ChromaDB."""
    materials = list_course_materials(course_id)
    if not materials:
        return {"imported": [], "skipped": 0, "total_chunks": 0, "message": "No Drive materials found in this course."}
    return import_selected_materials(course_name, materials)
