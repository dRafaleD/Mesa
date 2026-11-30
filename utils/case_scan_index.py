"""Create a local scan index using the same scan numbers as case commands."""

from datetime import datetime, timezone

from utils.language import message
from utils.research import INTELLIGENCE_KINDS, validate_case


SCAN_KINDS = ("username", "email", "domain", *INTELLIGENCE_KINDS)


def _timestamp(value: str) -> str | None:
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        if parsed.utcoffset() is not None:
            return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        pass
    return None


def case_scan_index(case: dict, *, kind: str | None = None, group: int | None = None,
                    stopped_only: bool = False) -> dict:
    validate_case(case)
    if kind is not None and kind not in SCAN_KINDS:
        raise ValueError(message("Choose a supported scan type.", "Desteklenen bir tarama türü seçin."))
    groups = {}
    scans = []
    for number, scan in enumerate(case["scans"], start=1):
        key = scan["kind"], scan["target"]
        group_number = groups.setdefault(key, len(groups) + 1)
        if ((kind is not None and scan["kind"] != kind)
                or (group is not None and group_number != group)
                or (stopped_only and not scan["stopped"])):
            continue
        rows = scan["rows"]
        carried = sum(bool(row.get("retained_from_previous_scan")) for row in rows)
        scans.append({
            "scan": number,
            "group": group_number,
            "kind": scan["kind"],
            "profile": scan["profile"],
            "checked_at_utc": _timestamp(scan["checked_at"]),
            "stopped": scan["stopped"],
            "rows": len(rows),
            "carried_rows": carried,
        })
    if group is not None and not 1 <= group <= len(groups):
        raise ValueError(message("Choose an existing scan group.", "Var olan bir tarama grubu seçin."))
    return {
        "schema_version": 1, "type": "mesa_case_scan_index",
        "total_scans": len(case["scans"]), "total_groups": len(groups), "scans": scans,
    }


def case_scan_index_text(result: dict) -> str:
    lines = [message("Scans shown: {shown}/{total} | Groups: {groups}",
                     "Gösterilen tarama: {shown}/{total} | Grup: {groups}",
                     shown=len(result["scans"]), total=result["total_scans"], groups=result["total_groups"])]
    for scan in result["scans"]:
        state = message("stopped", "durduruldu") if scan["stopped"] else message("finished", "tamamlandı")
        stamp = scan["checked_at_utc"] or message("time unavailable", "zaman bilgisi yok")
        lines.append(message(
            "#{scan} · Group {group} · {kind}/{profile} · {stamp} · {state} · {rows} rows ({carried_rows} carried)",
            "#{scan} · Grup {group} · {kind}/{profile} · {stamp} · {state} · {rows} satır ({carried_rows} taşınan)",
            stamp=stamp, state=state, **scan,
        ))
    return "\n".join(lines)
