"""Compare two observed snapshots from the same local Mesa case."""

from utils.language import message
from utils.research import compare_scans, validate_case


def compare_case_scans(case: dict, before: int, after: int) -> dict:
    validate_case(case)
    scans = case["scans"]
    if not 1 <= before < after <= len(scans):
        raise ValueError(message(
            "Choose two scan numbers in ascending order.",
            "Artan sırada iki tarama numarası seçin.",
        ))
    first, second = scans[before - 1], scans[after - 1]
    if (first["kind"], first["target"]) != (second["kind"], second["target"]):
        raise ValueError(message(
            "Both scans must have the same type and target.",
            "İki taramanın türü ve hedefi aynı olmalı.",
        ))

    snapshots = [
        {**scan, "rows": [row for row in scan["rows"] if not row.get("retained_from_previous_scan")]}
        for scan in (first, second)
    ]
    carried = [len(scan["rows"]) - len(snapshot["rows"]) for scan, snapshot in zip((first, second), snapshots)]
    diff = compare_scans(*snapshots)
    return {
        "schema_version": 1,
        "type": "mesa_case_comparison",
        "before_scan": before,
        "after_scan": after,
        "before_stopped": first["stopped"],
        "after_stopped": second["stopped"],
        "excluded_before": carried[0],
        "excluded_after": carried[1],
        "coverage_changed": diff["coverage_changed"] or any(carried) or first["stopped"] or second["stopped"],
        "changes": diff["changes"],
        "uncovered": diff["uncovered"],
    }


def case_comparison_text(result: dict) -> str:
    lines = [
        message("Scan #{before} → #{after}", "Tarama #{before} → #{after}",
                before=result["before_scan"], after=result["after_scan"]),
        message("Recorded changes: {count}", "Kaydedilen değişiklikler: {count}", count=len(result["changes"])),
    ]
    if result["coverage_changed"]:
        lines.append(message(
            "Coverage differs or is incomplete. Uncovered findings have no newer observation.",
            "Kapsam farklı veya eksik. Kapsam dışı bulgular için daha yeni gözlem yok.",
        ))
    if result["before_stopped"] or result["after_stopped"]:
        lines.append(message("At least one scan was stopped.", "En az bir tarama durduruldu."))
    if result["excluded_before"] or result["excluded_after"]:
        lines.append(message(
            "Excluded carried rows: {before} before, {after} after.",
            "Önceki taramalardan taşındığı için çıkarılan satırlar: önce {before}, sonra {after}.",
            before=result["excluded_before"], after=result["excluded_after"],
        ))
    for item in result["changes"]:
        line = f"{item['site']} · {item['type']}"
        if "field" in item:
            line += f" · {item['field']}"
        lines.extend((line, f"  {item.get('before', '–')} → {item.get('after', '–')}"))
    for key in result["uncovered"]:
        lines.append(message("Uncovered: {key}", "Kapsam dışı: {key}", key=key))
    return "\n".join(lines)
