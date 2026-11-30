"""Offline reconciliation of an asset inventory and a saved Mesa domain report."""

import csv
import io
import ipaddress
import json
from datetime import datetime
from pathlib import Path

from osint.domain_research import normalize_domain
from utils.language import message
from utils.public_data import public_url


MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_ASSETS = 2000


def _read_limited(path: Path) -> bytes:
    if not path.is_file():
        raise ValueError(message("Choose a readable file.", "Okunabilir bir dosya seçin."))
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
    except OSError as exc:
        raise ValueError(message("Could not read the file.", "Dosya okunamadı.")) from exc
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError(message("The file exceeds 2 MiB.", "Dosya 2 MiB sınırını aşıyor."))
    return raw


def _read_object(path: Path) -> dict:
    raw = _read_limited(path)
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError(message("Invalid JSON file.", "Geçersiz JSON dosyası.")) from exc
    if not isinstance(value, dict):
        raise ValueError(message("The JSON root must be an object.", "JSON kökü bir nesne olmalıdır."))
    return value


def _read_inventory_csv(path: Path) -> dict:
    raw = _read_limited(path)
    invalid = message(
        "Use a UTF-8 CSV with domain,hostname columns and one domain.",
        "domain,hostname sütunlarını ve tek alan adını içeren bir UTF-8 CSV kullanın.",
    )
    scope = None
    hosts = []
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = next(rows, [])
        if [column.strip().casefold() for column in header] != ["domain", "hostname"]:
            raise ValueError(invalid)
        for row in rows:
            if not row:
                continue
            if len(row) != 2 or len(hosts) >= MAX_ASSETS:
                raise ValueError(invalid)
            domain = normalize_domain(row[0])
            if scope is not None and domain != scope:
                raise ValueError(invalid)
            scope = domain
            hosts.append(row[1])
    except (csv.Error, UnicodeError) as exc:
        raise ValueError(invalid) from exc
    if scope is None:
        raise ValueError(invalid)
    return {"domain": scope, "assets": hosts}


def _in_scope(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _asset_scope(inventory: dict) -> tuple[str, set[str]]:
    scope = normalize_domain(inventory.get("domain"))
    assets = inventory.get("assets")
    if not isinstance(assets, list) or len(assets) > MAX_ASSETS:
        raise ValueError(message("Provide an assets array with up to 2,000 hostnames.",
                                 "En fazla 2.000 ana makine adı içeren bir assets dizisi girin."))
    hosts = set()
    for value in assets:
        host = normalize_domain(value)
        if not _in_scope(host, scope):
            raise ValueError(message("An inventory hostname is outside the declared domain.",
                                     "Envanterde belirtilen alanın dışında bir ana makine adı var."))
        hosts.add(host)
    return scope, hosts


def _dns_address_observed(row: dict, version: int) -> bool:
    records = row.get("records")
    if row.get("status") != "FOUND" or not isinstance(records, list):
        return False
    for value in records:
        if not isinstance(value, str):
            continue
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if address.version == version:
            return True
    return False


def reconcile_inventory(inventory: dict, report: dict) -> dict:
    scope, hosts = _asset_scope(inventory)
    domain_report = report.get("domain_research")
    if not isinstance(domain_report, dict):
        raise ValueError(message("Choose a Mesa JSON domain report.",
                                 "Mesa'nın alan adı araştırması JSON raporunu seçin."))
    if normalize_domain(domain_report.get("domain")) != scope:
        raise ValueError(message("The inventory and report must name the same domain.",
                                 "Envanter ve rapor aynı alan adını belirtmelidir."))

    sources: dict[str, list[dict]] = {}
    dns = domain_report.get("dns")
    address_coverage = {}
    for kind, version in (("A", 4), ("AAAA", 6)):
        row = dns.get(kind) if isinstance(dns, dict) else None
        if not isinstance(row, dict):
            address_coverage[kind] = "NOT_RECORDED"
            continue
        observed = _dns_address_observed(row, version)
        row_status = row.get("status")
        if not observed and row_status not in ("NO_RECORDS", "DOMAIN_NOT_FOUND"):
            row_status = "UNKNOWN"
        address_coverage[kind] = row_status
        if observed:
            sources.setdefault(scope, []).append({
                "kind": "dns_" + kind.lower(),
                "url": public_url(row.get("source_url")),
            })

    security = domain_report.get("security")
    ct = security.get("Certificate transparency") if isinstance(security, dict) else None
    ct = ct if isinstance(ct, dict) else {}
    names = ct.get("names")
    status = ct.get("status")
    if status not in ("FOUND", "NO_RECORDS", "UNKNOWN", "NOT_REQUESTED"):
        status = "NOT_RECORDED"
    if status == "FOUND" and (not isinstance(names, list) or not names):
        status = "UNKNOWN"
    truncated = ct.get("truncated") is True
    ignored = 0
    if status == "FOUND" and isinstance(names, list):
        truncated = truncated or len(names) > MAX_ASSETS
        ct_source = {"kind": "certificate_log", "url": public_url(ct.get("source_url"))}
        for value in names[:MAX_ASSETS]:
            try:
                host = normalize_domain(value)
            except ValueError:
                ignored += 1
                continue
            if not _in_scope(host, scope):
                ignored += 1
                continue
            evidence = sources.setdefault(host, [])
            if ct_source not in evidence:
                evidence.append(ct_source.copy())

    counts = {"listed_observed": 0, "listed_unobserved": 0, "record_only": 0}
    rows = []
    for host in sorted(hosts | sources.keys()):
        if host in hosts:
            key = "listed_observed" if host in sources else "listed_unobserved"
        else:
            key = "record_only"
        counts[key] += 1
        rows.append({"host": host, "status": key, "evidence": sources.get(host, [])})

    stamp = domain_report.get("checked_at")
    try:
        checked_at = datetime.fromisoformat(stamp[:64].replace("Z", "+00:00")).isoformat() if isinstance(stamp, str) else ""
    except ValueError:
        checked_at = ""
    return {
        "schema_version": 1,
        "domain": scope,
        "source_checked_at": checked_at,
        "coverage": {"dns_address_status": address_coverage, "certificate_log_status": status,
                     "certificate_log_truncated": truncated,
                     "ignored_certificate_names": ignored},
        "counts": counts,
        "assets": rows,
    }


def compare_inventory_files(inventory_path: Path, report_path: Path) -> dict:
    inventory = (_read_inventory_csv(inventory_path) if inventory_path.suffix.casefold() == ".csv"
                 else _read_object(inventory_path))
    return reconcile_inventory(inventory, _read_object(report_path))


def status_label(status: str) -> str:
    return {
        "listed_observed": message("Listed and observed", "Listede ve kayıtta var"),
        "listed_unobserved": message("Listed, no observation", "Listede var, gözlem yok"),
        "record_only": message("Record only", "Yalnızca kayıtta"),
    }.get(status, status)


def coverage_note() -> str:
    return message(
        "Certificate records may be historical. Missing observations do not establish removal.",
        "Sertifika kayıtları geçmişe ait olabilir. Gözlem eksikliği varlığın kaldırıldığını kanıtlamaz.",
    )


def evidence_label(kind: str) -> str:
    return {
        "dns_a": "DNS A",
        "dns_aaaa": "DNS AAAA",
        "certificate_log": message("Certificate log", "Sertifika kaydı"),
    }.get(kind, kind)


def inventory_summary_lines(result: dict) -> list[str]:
    coverage = result["coverage"]
    lines = [
        message("Domain: {domain}", "Alan adı: {domain}", domain=result["domain"]),
        message("Evidence date: {date}", "Kanıt tarihi: {date}",
                date=result["source_checked_at"] or message("Unavailable", "Bilinmiyor")),
        message("DNS address record status: {statuses}", "DNS adres kayıtlarının durumu: {statuses}",
                statuses=", ".join(f"{kind} {status}" for kind, status in coverage["dns_address_status"].items())),
        message("Certificate log status: {status}", "Sertifika kaynağı durumu: {status}",
                status=coverage["certificate_log_status"]),
    ]
    if coverage["certificate_log_truncated"]:
        lines.append(message("The certificate name list was truncated.", "Sertifika adları listesi kısaltılmış."))
    if coverage["ignored_certificate_names"]:
        lines.append(message("Ignored invalid or out-of-scope names: {count}",
                             "Atlanan geçersiz veya kapsam dışı adlar: {count}",
                             count=coverage["ignored_certificate_names"]))
    lines.append(coverage_note())
    lines.append("")
    lines.extend(f"{status_label(key)}: {count}" for key, count in result["counts"].items())
    return lines


def inventory_text(result: dict) -> str:
    lines = inventory_summary_lines(result)
    lines.append("")
    for row in result["assets"]:
        evidence = ", ".join(evidence_label(item["kind"]) for item in row["evidence"])
        line = f'{row["host"]} | {status_label(row["status"])}'
        lines.append(f"{line} | {evidence}" if evidence else line)
    return "\n".join(lines)
