"""Read-only triage of the latest observations in a saved Mesa case."""

from collections import Counter
from datetime import datetime

from utils.finding_reviews import evidence_fingerprint, index_case_observations
from utils.language import message
from utils.research import INTELLIGENCE_KINDS, validate_case


QUEUE_STATES = ("stale", "uncertain", "new")
PRIORITY_ORDER = ("high", "normal", "low")
MAX_LOCATIONS = 200


def collect_case_queue(case: dict) -> list[dict]:
    validate_case(case)
    observations, legacy_keys = index_case_observations(case, INTELLIGENCE_KINDS)
    return collect_indexed_queue(case, observations, legacy_keys)


def collect_indexed_queue(case: dict, observations: dict, legacy_keys: dict) -> list[dict]:
    """Collect review locations for an already validated and indexed case."""
    reviews = case.get("reviews", {})
    # Prefer the current key. Where legacy labels changed, prefer the most recently
    # saved unambiguous review, with the key as a deterministic tiebreaker.
    legacy_reviews = {}
    for key, candidates in legacy_keys.items():
        if key in observations or len(candidates) != 1:
            continue
        candidate = next(iter(candidates))
        review = reviews[key]
        rank = (datetime.fromisoformat(review["updated_at"]), key)
        if candidate not in legacy_reviews or rank > legacy_reviews[candidate][0]:
            legacy_reviews[candidate] = (rank, review)

    entries = []
    for key, (scan_number, row_number, row) in observations.items():
        review = reviews.get(key)
        if review is None and key in legacy_reviews:
            review = legacy_reviews[key][1]
        if review is None:
            if str(row.get("status", "")).lower() not in ("found", "possible"):
                continue
            queue_state, queue_priority = "new", "normal"
        else:
            stale = review["evidence_fingerprint"] != evidence_fingerprint(row)
            queue_state = "stale" if stale else review["state"]
            queue_priority = review["priority"]
        if queue_state not in QUEUE_STATES:
            continue
        entries.append({
            "scan": scan_number, "row": row_number, "state": queue_state, "priority": queue_priority,
            "carried": bool(row.get("retained_from_previous_scan")),
        })

    entries.sort(key=lambda entry: (
        PRIORITY_ORDER.index(entry["priority"]), QUEUE_STATES.index(entry["state"]), -entry["scan"], entry["row"],
    ))
    return entries


def summarize_case_queue(entries: list[dict], *, state: str | None = None,
                         priority: str | None = None, include_all: bool = False) -> dict:
    if state is not None and state not in QUEUE_STATES:
        raise ValueError(message("Unknown queue state.", "Bilinmeyen kuyruk durumu."))
    if priority is not None and priority not in PRIORITY_ORDER:
        raise ValueError(message("Unknown priority.", "Bilinmeyen öncelik."))
    counts = Counter(entry["state"] for entry in entries)
    matches = [entry for entry in entries
               if (state is None or entry["state"] == state) and (priority is None or entry["priority"] == priority)]
    locations = matches if include_all else matches[:MAX_LOCATIONS]
    return {
        "schema_version": 1, "type": "mesa_case_queue",
        "totals": {key: counts[key] for key in QUEUE_STATES},
        "matching": len(matches), "locations": locations,
        "omitted_locations": len(matches) - len(locations),
    }


def case_queue(case: dict, *, state: str | None = None, priority: str | None = None,
               include_all: bool = False) -> dict:
    return summarize_case_queue(collect_case_queue(case), state=state, priority=priority, include_all=include_all)


def case_queue_text(result: dict) -> str:
    states = {
        "stale": message("Evidence changed", "Kanıt değişti"),
        "uncertain": message("Uncertain", "Kararsız"),
        "new": message("Pending review", "İnceleme bekliyor"),
    }
    priorities = {
        "high": message("High", "Yüksek"), "normal": message("Normal", "Normal"), "low": message("Low", "Düşük"),
    }
    lines = [
        message("Matching findings: {count}", "Eşleşen bulgu: {count}", count=result["matching"]),
        message("Case totals · Changed: {stale} | Uncertain: {uncertain} | Pending: {new}",
                "Vaka toplamı · Kanıtı değişen: {stale} | Kararsız: {uncertain} | Bekleyen: {new}", **result["totals"]),
    ]
    for entry in result["locations"]:
        location = message("Scan #{scan}, row #{row}", "Tarama #{scan}, satır #{row}", **entry)
        carried = message(" · carried", " · taşınan") if entry["carried"] else ""
        lines.append(f"{location} · {states[entry['state']]} · {priorities[entry['priority']]}{carried}")
    if result["omitted_locations"]:
        lines.append(message("Additional locations: {count}", "Gösterilmeyen konum: {count}",
                             count=result["omitted_locations"]))
    return "\n".join(lines)
