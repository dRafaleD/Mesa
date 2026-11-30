"""Summarize recorded source addresses in a local case."""

from collections import Counter
import re
from urllib.parse import urlsplit

from utils.language import message
from utils.public_data import public_url
from utils.research import validate_case


MAX_LISTED = 100
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _source_host(value) -> str:
    url = public_url(value)
    if not url:
        return ""
    host = (urlsplit(url).hostname or "").rstrip(".")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return ""
    if len(host) <= 253 and all(_LABEL.fullmatch(label) for label in host.split(".")):
        return host
    return ""


def _row_source(row: dict) -> tuple[str, str]:
    card = row.get("evidence_card", {})
    response = row.get("response_evidence")
    if isinstance(response, dict):
        host = _source_host(response.get("source_url"))
        if host:
            return "response", host
    host = _source_host(card.get("source_url"))
    if host:
        return ("response" if card.get("source_type") == "response" else "recorded"), host
    metadata = row.get("public_metadata", {})
    for address in (row.get("source_url"), metadata.get("source_url"),
                    metadata.get("commit_url"), metadata.get("record_url")):
        host = _source_host(address)
        if host:
            return "recorded", host
    host = _source_host(row.get("url"))
    return ("result_link", host) if host else ("missing_url", "")


def case_sources(case: dict, scan_number: int | None = None) -> dict:
    validate_case(case)
    scans = case["scans"]
    if scan_number is not None and not 1 <= scan_number <= len(scans):
        raise ValueError(message("Choose an existing scan number.", "Var olan bir tarama numarası seçin."))
    selected = (enumerate(scans, start=1) if scan_number is None
                else [(scan_number, scans[scan_number - 1])])
    totals = Counter()
    hosts = Counter()
    summaries, missing_locations = [], []
    for number, scan in selected:
        counts = Counter()
        for row_number, row in enumerate(scan["rows"], start=1):
            source_type, host = _row_source(row)
            counts[source_type] += 1
            counts["carried"] += bool(row.get("retained_from_previous_scan"))
            if host:
                hosts[host] += 1
            elif len(missing_locations) < MAX_LISTED:
                missing_locations.append({"scan": number, "row": row_number})
        counts["rows"] = len(scan["rows"])
        totals.update(counts)
        summaries.append({"scan": number, **_counts(counts)})
    ranked = sorted(hosts.items(), key=lambda item: (-item[1], item[0]))
    return {
        "schema_version": 1,
        "type": "mesa_case_sources",
        "totals": _counts(totals),
        "scans": summaries,
        "hosts": [{"host": host, "rows": count} for host, count in ranked[:MAX_LISTED]],
        "omitted_hosts": max(0, len(ranked) - MAX_LISTED),
        "missing_locations": missing_locations,
        "omitted_missing_locations": totals["missing_url"] - len(missing_locations),
    }


def _counts(counter: Counter) -> dict:
    return {key: counter[key] for key in ("rows", "response", "recorded", "result_link", "missing_url", "carried")}


def case_sources_text(result: dict) -> str:
    lines = [
        message("Rows: {rows} | Recorded response: {response} | Recorded source: {recorded} | Result link: {result_link}",
                "Satır: {rows} | Kayıtlı yanıt: {response} | Kayıtlı kaynak: {recorded} | Sonuç bağlantısı: {result_link}",
                **result["totals"]),
        message("Rows without a source URL: {missing_url} | Carried rows: {carried}",
                "Kaynak bağlantısı olmayan satır: {missing_url} | Taşınan satır: {carried}", **result["totals"]),
    ]
    for entry in result["hosts"]:
        lines.append(message("{host} · {rows} rows", "{host} · {rows} satır", **entry))
    if result["omitted_hosts"]:
        lines.append(message("Additional hosts: {count}", "Gösterilmeyen kaynak alanı: {count}", count=result["omitted_hosts"]))
    for entry in result["missing_locations"]:
        lines.append(message("No source URL · scan #{scan}, row #{row}", "Kaynak bağlantısı yok · tarama #{scan}, satır #{row}", **entry))
    if result["omitted_missing_locations"]:
        lines.append(message("Additional rows without URLs: {count}", "Gösterilmeyen bağlantısız satır: {count}",
                             count=result["omitted_missing_locations"]))
    return "\n".join(lines)
