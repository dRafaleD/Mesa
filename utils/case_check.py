"""Inspect a local Mesa case without changing its scans or reviews."""

from datetime import datetime

from utils.finding_reviews import evidence_fingerprint, finding_id
from utils.language import message
from utils.research import INTELLIGENCE_KINDS, validate_case


def _valid_timestamp(value: str) -> bool:
    try:
        stamp = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        return stamp.utcoffset() is not None
    except (ValueError, OverflowError):
        return False


def check_case(case: dict) -> dict:
    validate_case(case)
    scans = case["scans"]
    reviews = case.get("reviews", {})
    latest = {}
    legacy_keys: dict[str, set[str]] = {}
    malformed_timestamps = 0
    stopped = 0
    row_count = 0
    for scan in scans:
        malformed_timestamps += int(not _valid_timestamp(scan["checked_at"]))
        stopped += int(scan["stopped"])
        row_count += len(scan["rows"])
        for row in scan["rows"]:
            key = finding_id(scan, row)
            latest[key] = row
            if reviews and scan["kind"] in INTELLIGENCE_KINDS:
                legacy_key = finding_id(scan, row, legacy=True)
                if legacy_key in reviews:
                    legacy_keys.setdefault(legacy_key, set()).add(key)

    counts = {"current": 0, "stale": 0, "unmatched": 0, "ambiguous": 0, "superseded": 0}
    for key, review in reviews.items():
        if key in latest:
            matched = key
        else:
            candidates = legacy_keys.get(key, set())
            if not candidates:
                counts["unmatched"] += 1
                continue
            if len(candidates) > 1:
                counts["ambiguous"] += 1
                continue
            matched = next(iter(candidates))
            if matched in reviews:
                counts["superseded"] += 1
                continue
        stale = review["evidence_fingerprint"] != evidence_fingerprint(latest[matched])
        counts["stale" if stale else "current"] += 1

    attention = any((stopped, malformed_timestamps, counts["stale"], counts["unmatched"], counts["ambiguous"]))
    return {
        "schema_version": 1,
        "type": "mesa_case_check",
        "status": "attention" if attention else "ok",
        "scans": {
            "total": len(scans), "stopped": stopped,
            "missing_or_invalid_timestamps": malformed_timestamps, "rows": row_count,
        },
        "findings": {"distinct": len(latest)},
        "reviews": {"total": len(reviews), **counts},
    }


def case_check_text(result: dict) -> str:
    scans, reviews = result["scans"], result["reviews"]
    title = message("Case check", "Vaka kontrolü")
    status = (
        message("Needs attention", "İnceleme gerekiyor")
        if result["status"] == "attention" else message("OK", "Sorun bulunmadı")
    )
    lines = [
        f"{title} | {status}",
        message("Scans: {total} | Stopped: {stopped} | Rows: {rows}",
                "Tarama: {total} | Durdurulan: {stopped} | Satır: {rows}", **scans),
        message("Distinct findings: {count}", "Farklı bulgu: {count}", count=result["findings"]["distinct"]),
        message("Missing or invalid scan timestamps: {count}", "Eksik veya geçersiz tarama zamanı: {count}",
                count=scans["missing_or_invalid_timestamps"]),
        message("Reviews: {total} | Current: {current} | Evidence changed: {stale}",
                "İnceleme: {total} | Güncel: {current} | Kanıtı değişen: {stale}", **reviews),
        message("Unmatched: {unmatched} | Ambiguous: {ambiguous} | Superseded legacy records: {superseded}",
                "Eşleşmeyen: {unmatched} | Belirsiz: {ambiguous} | Güncel kaydı bulunan eski kayıt: {superseded}",
                **reviews),
    ]
    return "\n".join(lines)
