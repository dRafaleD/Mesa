"""Find recorded observations in explicitly selected local cases."""

from collections.abc import Sequence
from pathlib import Path

from utils.finding_reviews import search_text
from utils.language import message
from utils.research import load_case


MAX_FILES = 20
MAX_LOCATIONS = 200
_ROW_FIELDS = ("platform", "service", "status", "detail", "url", "source_url")
_METADATA_FIELDS = ("display_name", "bio", "title", "candidate_domain", "linked_domain", "source_url")


def _matches(row: dict, phrase: str) -> bool:
    metadata = row.get("public_metadata", {})
    candidates = [
        *(row.get(field) for field in _ROW_FIELDS),
        *(metadata.get(field) for field in _METADATA_FIELDS),
        row.get("evidence_card", {}).get("source_url"),
    ]
    return any(isinstance(value, str) and phrase in search_text(value) for value in candidates)


def find_in_cases(query: str, paths: Sequence[Path]) -> dict:
    phrase = search_text(query.strip())
    if not phrase or len(query) > 200:
        raise ValueError(message("Enter a search phrase of 1–200 characters.", "1–200 karakterlik bir arama ifadesi girin."))
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(message("Select 1–{limit} cases.", "1–{limit} vaka seçin.", limit=MAX_FILES))

    files, locations = [], []
    for file_number, path in enumerate(paths, start=1):
        entry = {"file": file_number, "name": path.name, "matches": 0, "readable": False}
        files.append(entry)
        try:
            if not path.is_file():
                continue
            case = load_case(path)
        except (OSError, ValueError, TypeError):
            continue
        entry["readable"] = True
        for scan_number, scan in enumerate(case["scans"], start=1):
            for row_number, row in enumerate(scan["rows"], start=1):
                if not _matches(row, phrase):
                    continue
                entry["matches"] += 1
                if len(locations) < MAX_LOCATIONS:
                    locations.append({
                        "file": file_number, "scan": scan_number, "row": row_number,
                        "carried": bool(row.get("retained_from_previous_scan")),
                    })

    total = sum(entry["matches"] for entry in files)
    return {
        "schema_version": 1, "type": "mesa_case_search",
        "files": files, "total_matches": total, "locations": locations,
        "omitted_locations": total - len(locations),
    }


def case_search_text(result: dict) -> str:
    lines = [message("Matching rows: {total}", "Eşleşen satır: {total}", total=result["total_matches"])]
    for entry in result["files"]:
        name = "".join(char if char.isprintable() else " " for char in entry["name"])
        detail = (
            message("{count} matches", "{count} eşleşme", count=entry["matches"])
            if entry["readable"] else message("could not read case", "vaka okunamadı")
        )
        lines.append(f"#{entry['file']} · {name} · {detail}")
    for hit in result["locations"]:
        label = message("File #{file}, scan #{scan}, row #{row}",
                        "Dosya #{file}, tarama #{scan}, satır #{row}", **hit)
        if hit["carried"]:
            label += message(" · carried from a previous scan", " · önceki taramadan taşındı")
        lines.append(label)
    if result["omitted_locations"]:
        lines.append(message("Additional locations: {count}", "Gösterilmeyen konum: {count}",
                             count=result["omitted_locations"]))
    return "\n".join(lines)
