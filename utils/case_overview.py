"""Build a local case overview from the same checks and queue used elsewhere."""

from collections import Counter

from utils.case_check import case_check_text, check_indexed_case
from utils.case_queue import PRIORITY_ORDER, QUEUE_STATES, case_queue_text, collect_indexed_queue
from utils.finding_reviews import index_case_observations
from utils.language import message
from utils.research import INTELLIGENCE_KINDS, validate_case


NEXT_REVIEW_LIMIT = 5


def case_overview(case: dict) -> dict:
    validate_case(case)
    observations, legacy_keys = index_case_observations(case, INTELLIGENCE_KINDS)
    diagnostics = check_indexed_case(case, observations, legacy_keys)
    queue = collect_indexed_queue(case, observations, legacy_keys)
    states = Counter(entry["state"] for entry in queue)
    priorities = Counter(entry["priority"] for entry in queue)
    kinds = Counter(scan["kind"] for scan in case["scans"])
    stopped = Counter(scan["kind"] for scan in case["scans"] if scan["stopped"])
    return {
        "schema_version": 1,
        "type": "mesa_case_overview",
        "diagnostics": diagnostics,
        "scan_types": [{"kind": kind, "scans": count, "stopped": stopped[kind]}
                       for kind, count in sorted(kinds.items())],
        "queue": {
            "matching": len(queue),
            "totals": {state: states[state] for state in QUEUE_STATES},
            "priorities": {priority: priorities[priority] for priority in PRIORITY_ORDER},
            "locations": queue[:NEXT_REVIEW_LIMIT],
            "omitted_locations": max(0, len(queue) - NEXT_REVIEW_LIMIT),
        },
    }


def case_overview_text(overview: dict) -> str:
    lines = [case_check_text(overview["diagnostics"])]
    if overview["scan_types"]:
        lines.extend(("", message("Scans by type", "Türlere göre taramalar")))
        for entry in overview["scan_types"]:
            lines.append(message("{kind} · {scans} scans · {stopped} stopped",
                                 "{kind} · {scans} tarama · {stopped} durduruldu", **entry))
    queue = overview["queue"]
    lines.extend(("", message("Review queue", "İnceleme kuyruğu"),
                  message("High: {high} | Normal: {normal} | Low: {low}",
                          "Yüksek: {high} | Normal: {normal} | Düşük: {low}", **queue["priorities"]),
                  case_queue_text(queue)))
    return "\n".join(lines)
