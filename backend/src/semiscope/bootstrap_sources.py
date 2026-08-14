from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

import httpx
from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal, init_db
from .domain import DocumentVersion, Source
from .ingest import MAX_DOWNLOAD_BYTES, _extension, _extract_text
from .seed import seed_database


OFFICIAL_FALLBACKS = {
    "doc-cxmt-gov-2019": {
        "url": "https://cczx.wuhu.gov.cn/cxzx/cyqy/8015610.html",
        "source_id": "wuhu-gov",
        "source_name": "芜湖市产业创新中心",
        "base_url": "https://cczx.wuhu.gov.cn/",
    }
}


def _download(url: str, timeout: int) -> tuple[bytes, str]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/138.0 Safari/537.36 SemiScope-CN/0.1"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
    }
    with httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers=headers,
    ) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_bytes():
                content.extend(chunk)
                if len(content) > MAX_DOWNLOAD_BYTES:
                    raise ValueError("文件超过50MB安全上限")
            media_type = response.headers.get(
                "content-type", "text/html"
            ).split(";")[0]
    return bytes(content), media_type


def archive_seed_sources() -> dict:
    """Archive public seed sources without invoking any AI service."""
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    summary: dict[str, object] = {
        "archived": 0,
        "skipped": 0,
        "failed": [],
        "ai_calls": 0,
    }
    with SessionLocal() as session:
        seed_database(session)
        documents = list(
            session.scalars(
                select(DocumentVersion).order_by(DocumentVersion.disclosed_at)
            )
        )
        for document in documents:
            if document.sha256 and document.local_path:
                summary["skipped"] = int(summary["skipped"]) + 1
                continue
            try:
                download_url = document.source_url
                try:
                    content, media_type = _download(
                        download_url, settings.request_timeout_seconds
                    )
                except httpx.HTTPStatusError:
                    fallback = OFFICIAL_FALLBACKS.get(document.id)
                    if not fallback:
                        raise
                    download_url = fallback["url"]
                    content, media_type = _download(
                        download_url, settings.request_timeout_seconds
                    )
                    fallback_source = session.get(Source, fallback["source_id"])
                    if not fallback_source:
                        fallback_source = Source(
                            id=fallback["source_id"],
                            name=fallback["source_name"],
                            base_url=fallback["base_url"],
                            grade="S",
                            source_type="government",
                            access_mode="public-web",
                            status="healthy",
                        )
                        session.add(fallback_source)
                        session.flush()
                    document.source_id = fallback_source.id
                    document.source_url = download_url
                digest = hashlib.sha256(content).hexdigest()
                extension = _extension(media_type, download_url)
                folder = (
                    settings.raw_root
                    / document.disclosed_at[:4]
                    / document.disclosed_at[5:7]
                )
                folder.mkdir(parents=True, exist_ok=True)
                destination = folder / f"{digest}{extension}"
                if not destination.exists():
                    destination.write_bytes(content)
                extracted_text, parser = _extract_text(content, media_type)
                document.sha256 = digest
                document.media_type = media_type
                document.local_path = str(destination)
                document.extracted_text = extracted_text
                document.parser_name = parser
                document.parser_version = "1"
                source = session.get(Source, document.source_id)
                if source:
                    source.last_success_at = datetime.utcnow()
                    source.last_error = None
                    source.status = "healthy"
                session.commit()
                summary["archived"] = int(summary["archived"]) + 1
                print(f"[ARCHIVED] {document.id} -> {destination}")
            except Exception as exc:
                session.rollback()
                source = session.get(Source, document.source_id)
                if source:
                    source.last_error = f"{type(exc).__name__}: {exc}"[:1000]
                    source.status = "manual"
                    session.commit()
                summary["failed"].append(
                    {
                        "document_id": document.id,
                        "url": document.source_url,
                        "reason": f"{type(exc).__name__}: {exc}",
                    }
                )
                print(f"[FAILED] {document.id}: {type(exc).__name__}: {exc}")
    return summary


if __name__ == "__main__":
    result = archive_seed_sources()
    print(
        "归档完成："
        f"{result['archived']} 成功，{result['skipped']} 跳过，"
        f"{len(result['failed'])} 需人工补录，AI调用 0 次。"
    )
