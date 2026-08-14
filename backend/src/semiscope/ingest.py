from __future__ import annotations

import hashlib
import io
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .domain import DocumentVersion, Evidence, Source
from .schemas import ManualEvidenceCreate


MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
SAFE_SOURCE_ID = re.compile(r"[^a-z0-9-]+")


def _extension(media_type: str, url: str) -> str:
    if "pdf" in media_type.lower() or url.lower().endswith(".pdf"):
        return ".pdf"
    if "json" in media_type.lower():
        return ".json"
    return ".html"


def _extract_text(content: bytes, media_type: str) -> tuple[str, str]:
    if "pdf" in media_type.lower() or content.startswith(b"%PDF"):
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            pages.append(f"\n--- PAGE {page_number} ---\n{text}")
        return "\n".join(pages), "pypdf"

    soup = BeautifulSoup(content, "html.parser")
    for node in soup(["script", "style", "noscript"]):
        node.decompose()
    return "\n".join(soup.stripped_strings), "beautifulsoup4"


def ingest_manual_url(
    session: Session, settings: Settings, payload: ManualEvidenceCreate
) -> dict:
    parsed = urlparse(str(payload.source_url))
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("只允许公开的HTTP或HTTPS地址")

    source_id = SAFE_SOURCE_ID.sub(
        "-", payload.source_name.lower().replace(" ", "-")
    ).strip("-")[:64] or "manual-source"
    source = session.get(Source, source_id)
    if not source:
        source = Source(
            id=source_id,
            name=payload.source_name,
            base_url=f"{parsed.scheme}://{parsed.netloc}/",
            grade=payload.source_grade,
            source_type="manual-public-source",
            access_mode="manual-url",
            status="manual",
        )
        session.add(source)
        session.flush()

    headers = {
        "User-Agent": "SemiScope-CN/0.1 (local research; contact: local-user)"
    }
    with httpx.Client(
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
        headers=headers,
    ) as client:
        with client.stream("GET", str(payload.source_url)) as response:
            response.raise_for_status()
            chunks: list[bytes] = []
            size = 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_DOWNLOAD_BYTES:
                    raise ValueError("文件超过50MB首版安全上限")
                chunks.append(chunk)
            content = b"".join(chunks)
            media_type = response.headers.get("content-type", "text/html").split(
                ";"
            )[0]

    digest = hashlib.sha256(content).hexdigest()
    existing = session.scalar(
        select(DocumentVersion).where(DocumentVersion.sha256 == digest)
    )
    if existing:
        return {
            "document_id": existing.id,
            "duplicate": True,
            "sha256": digest,
            "local_path": existing.local_path,
        }

    today = datetime.now().astimezone()
    extension = _extension(media_type, str(payload.source_url))
    folder = settings.raw_root / today.strftime("%Y") / today.strftime("%m")
    folder.mkdir(parents=True, exist_ok=True)
    file_path = folder / f"{digest}{extension}"
    file_path.write_bytes(content)

    extracted_text, parser_name = _extract_text(content, media_type)
    document_id = f"doc-{digest[:24]}"
    evidence_id = f"evi-{digest[:24]}"
    document = DocumentVersion(
        id=document_id,
        source_id=source.id,
        entity_id=payload.entity_id,
        title=payload.title,
        source_url=str(payload.source_url),
        sha256=digest,
        media_type=media_type,
        local_path=str(file_path),
        extracted_text=extracted_text,
        event_date=payload.event_date,
        disclosed_at=payload.disclosed_at,
        collected_at=today.date().isoformat(),
        valid_from=payload.disclosed_at,
        label_only=payload.label_only,
        parser_name=parser_name,
        parser_version="1",
    )
    evidence = Evidence(
        id=evidence_id,
        document_id=document_id,
        entity_id=payload.entity_id,
        title=payload.title,
        quote=payload.quote or extracted_text[:500],
        location=payload.location or "人工录入；等待精确定位",
        source_grade=payload.source_grade,
        independence_group=f"{parsed.netloc}:{digest[:12]}",
        supports=True,
    )
    session.add_all([document, evidence])
    source.last_success_at = datetime.utcnow()
    session.commit()
    return {
        "document_id": document_id,
        "evidence_id": evidence_id,
        "duplicate": False,
        "sha256": digest,
        "local_path": str(file_path),
        "parser": parser_name,
        "characters": len(extracted_text),
    }


def parse_local_file(path: Path) -> tuple[str, str]:
    content = path.read_bytes()
    media_type = "application/pdf" if content.startswith(b"%PDF") else "text/html"
    return _extract_text(content, media_type)
