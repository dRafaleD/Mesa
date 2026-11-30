"""Build aggregate sharing summaries without copying case or report identifiers."""

import json
from datetime import datetime, timezone
from pathlib import Path

from utils.language import message
from utils.research import INTELLIGENCE_KINDS, MAX_CASE_BYTES


CASE_KINDS = ("username", "email", "domain", *INTELLIGENCE_KINDS)
STATUSES = ("found", "possible", "not_found", "no_public_evidence", "manual", "unknown")
ALIASES = {
    "no_records": "not_found",
    "domain_not_found": "not_found",
    "not_requested": "unknown",
}
LABELS = {
    "username": ("Username", "Kullanıcı adı"), "email": ("Email", "E-posta"),
    "domain": ("Domain", "Alan adı"), "history": ("Web history", "Web geçmişi"),
    "brand": ("Brand", "Marka"), "organization": ("Organization", "Kurum"),
    "mentions": ("Mentions", "Bahsedilmeler"), "found": ("Observed", "Gözlendi"),
    "possible": ("Possible", "Olası"), "not_found": ("Not found", "Bulunamadı"),
    "no_public_evidence": ("No public evidence", "Açık kanıt yok"),
    "manual": ("Manual", "Elle inceleme"), "unknown": ("Unknown", "Belirsiz"),
}


def label(key: str) -> str:
    return message(*LABELS[key])


def _month(value: object) -> str:
    if not isinstance(value, str) or len(value) > 64:
        return ""
    try:
        stamp = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return ""
    return f"{stamp.year:04d}-{stamp.month:02d}"


def _status(row: dict) -> str:
    raw = row.get("status")
    normalized = raw.strip().lower() if isinstance(raw, str) else ""
    status = ALIASES.get(normalized, normalized)
    if status == "found" and row.get("reliability") == "unreliable":
        return "possible"
    return status if status in STATUSES else "unknown"


def _rows(value):
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _report_scans(report: dict):
    username = report.get("osint_username")
    if isinstance(username, dict):
        yield "username", _rows(username.get("results")), username.get("checked_at"), False
    email = report.get("osint_email")
    if isinstance(email, dict):
        results = email.get("results")
        rows = _rows(results.get("accounts")) + _rows(results.get("breaches")) if isinstance(results, dict) else []
        yield "email", rows, email.get("checked_at"), False
    domain = report.get("domain_research")
    if isinstance(domain, dict):
        dns, security = domain.get("dns"), domain.get("security")
        rows = [domain.get("rdap")]
        if isinstance(dns, dict):
            rows.extend(dns.get(key) for key in ("A", "AAAA", "NS", "MX"))
        if isinstance(security, dict):
            rows.extend(security.get(key) for key in ("SPF", "DMARC", "DNSSEC", "Certificate transparency"))
        yield "domain", _rows(rows), domain.get("checked_at"), False
    for scan in _rows(report.get("public_research")):
        kind = scan.get("kind")
        if kind in INTELLIGENCE_KINDS:
            yield kind, _rows(scan.get("rows")), scan.get("checked_at"), scan.get("stopped") is True


def build_share_summary(data: dict, *, include_dates=True) -> dict:
    if not isinstance(data, dict):
        raise ValueError(message("Choose a Mesa case or scan report.", "Mesa vaka veya tarama raporunu seçin."))
    case_scans = data.get("scans")
    if type(data.get("version")) is int and data["version"] == 1 and isinstance(case_scans, list):
        scans = ((item.get("kind"), _rows(item.get("rows")), item.get("checked_at"), item.get("stopped") is True)
                 for item in _rows(case_scans))
        source = "case"
    else:
        scans = _report_scans(data)
        source = "report"

    by_kind = {}
    months = set()
    for kind, rows, checked_at, stopped in scans:
        if not isinstance(kind, str) or kind not in CASE_KINDS:
            continue
        totals = by_kind.setdefault(kind, {
            "scans": 0, "stopped_scans": 0, "statuses": dict.fromkeys(STATUSES, 0),
        })
        totals["scans"] += 1
        totals["stopped_scans"] += int(stopped)
        if include_dates:
            month = _month(checked_at)
            if month:
                months.add(month)
        for row in rows:
            totals["statuses"][_status(row)] += 1
    if source == "report" and not by_kind:
        raise ValueError(message("Choose a Mesa case or scan report.", "Mesa vaka veya tarama raporunu seçin."))
    return {
        "schema_version": 1,
        "type": "mesa_share_summary",
        "source_type": source,
        "months": {"first": min(months), "last": max(months)} if months else None,
        "scan_count": sum(item["scans"] for item in by_kind.values()),
        "row_count": sum(sum(item["statuses"].values()) for item in by_kind.values()),
        "by_kind": {key: by_kind[key] for key in CASE_KINDS if key in by_kind},
    }


def load_share_summary(path: Path, *, include_dates=True) -> dict:
    if not path.is_file():
        raise ValueError(message("Choose a readable Mesa file.", "Okunabilir bir Mesa dosyası seçin."))
    with path.open("rb") as stream:
        raw = stream.read(MAX_CASE_BYTES + 1)
    if len(raw) > MAX_CASE_BYTES:
        raise ValueError(message("The Mesa file exceeds 20 MB.", "Mesa dosyası 20 MB sınırını aşıyor."))
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError(message("Invalid JSON file.", "Geçersiz JSON dosyası.")) from exc
    return build_share_summary(data, include_dates=include_dates)


def summary_lines(summary: dict, *, include_groups=True) -> list[str]:
    lines = [
        message("Scans: {scans} | Rows: {rows}", "Taramalar: {scans} | Satırlar: {rows}",
                scans=summary["scan_count"], rows=summary["row_count"]),
    ]
    if summary["months"]:
        months = summary["months"]
        lines.append(message("Period: {first} to {last}", "Dönem: {first} - {last}", **months))
    lines.append(message("Counts describe recorded rows. The same finding may occur in multiple scans.",
                         "Sayılar kayıtlı satırları gösterir. Aynı bulgu birden fazla taramada yer alabilir."))
    if not include_groups:
        return lines
    for kind, group in summary["by_kind"].items():
        totals = ", ".join(f"{label(status)}: {count}" for status, count in group["statuses"].items() if count)
        lines.append(message("{kind}: {scans} scans, {stopped} stopped",
                             "{kind}: {scans} tarama, {stopped} durduruldu",
                             kind=label(kind), scans=group["scans"], stopped=group["stopped_scans"]))
        if totals:
            lines.append(f"  {totals}")
    return lines
