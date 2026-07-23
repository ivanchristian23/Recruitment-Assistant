import io

import clamd

from .config import get_settings


PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def validate_cv_content(content: bytes, filename: str) -> str:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix == "pdf" and content.startswith(b"%PDF-"):
        return PDF_MIME
    if suffix == "docx" and content.startswith(b"PK"):
        return DOCX_MIME
    raise ValueError("The file contents do not match a supported PDF or DOCX file")


def scan_for_malware(content: bytes) -> str:
    settings = get_settings()
    if not settings.clamd_host:
        if settings.require_malware_scan:
            raise RuntimeError("Malware scanning is required but not configured")
        return "not_configured"
    try:
        scanner = clamd.ClamdNetworkSocket(settings.clamd_host, settings.clamd_port)
        result = scanner.instream(io.BytesIO(content))
    except Exception as exc:
        if settings.require_malware_scan:
            raise RuntimeError("Malware scanner is unavailable") from exc
        return "unavailable"
    status, signature = result.get("stream", ("ERROR", "Unknown scanner response"))
    if status == "FOUND":
        raise ValueError(f"Malware detected: {signature}")
    if status != "OK":
        raise RuntimeError(f"Malware scan failed: {signature}")
    return "clean"
