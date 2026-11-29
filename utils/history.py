"""Local scan history storage and diffing for Mesa."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from utils.app_paths import user_state_dir
from utils.atomic_write import write_atomic
from utils.app_logging import get_logger, safe_log
from utils.profiles import DEFAULT_SCAN_PROFILE, normalize_scan_profile


HISTORY_VERSION = 1
LOGGER = get_logger("history")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _hash_value(value: str, *, casefold: bool = False) -> str:
    normalized = value.strip()
    if casefold:
        normalized = normalized.casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def get_history_dir() -> Path:
    return user_state_dir("history")


def _snapshot_file(scope_id: str, history_dir: Path | None = None) -> Path:
    root = history_dir or get_history_dir()
    return root / "snapshots" / f"{scope_id}.jsonl"


@contextmanager
def _history_lock(root: Path):
    """Serialize read/modify/write and clear operations across Mesa processes."""
    root.mkdir(parents=True, exist_ok=True)
    # Keep the lock outside snapshots so clearing history cannot replace it.
    with (root / ".history.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield  # Closing this handle also releases the operating-system lock.


def clear_scan_history(history_dir: Path | None = None) -> dict[str, Any]:
    root = history_dir or get_history_dir()
    snapshots_dir = root / "snapshots"
    removed = 0
    failed = 0
    try:
        with _history_lock(root):
            try:
                entries = list(snapshots_dir.iterdir())
            except FileNotFoundError:
                entries = []
            for entry in entries:
                try:
                    if not entry.is_symlink() and entry.is_dir():
                        shutil.rmtree(entry)
                    else:
                        entry.unlink()
                    removed += 1
                except FileNotFoundError:
                    continue
                except OSError as exc:
                    failed += 1
                    safe_log(LOGGER, logging.WARNING, "Failed to clear history entry at %s: %s", entry, exc)
    except OSError as exc:
        safe_log(LOGGER, logging.WARNING, "Failed to access history while clearing %s: %s", root, exc)
        return {"cleared": False, "removed_files": removed, "path": str(root)}
    return {"cleared": failed == 0, "removed_files": removed, "path": str(root)}


FINDING_STRENGTH = {"UNRELIABLE": 1, "POSSIBLE": 2, "FOUND": 3}


def _finding_key(category: str, label: str, query_hash: str = "") -> str:
    key = f"{category}|{label.strip().casefold()}"
    return f"{key}|{query_hash}" if query_hash else key


def _record_finding(records, category, label, status, query_hash=""):
    if not isinstance(label, str) or not label.strip():
        return
    key = _finding_key(category, label, query_hash)
    old = records.get(key)
    if old is None or FINDING_STRENGTH[status] > FINDING_STRENGTH[old["status"]]:
        records[key] = {"key": key, "label": label.strip(), "category": category, "status": status}
        if query_hash:
            records[key]["query_hash"] = query_hash


def _record_check(checks: dict[str, str], category: str, label: Any, status: str, query_hash: str = "") -> None:
    if not isinstance(label, str) or not label.strip():
        return
    key = _finding_key(category, label, query_hash)
    if key not in checks or checks[key] == "NOT_FOUND":
        checks[key] = status or "UNKNOWN"


def _normalize_findings(data: dict[str, Any]):
    findings: dict[str, dict[str, str]] = {}
    breaches: dict[str, dict[str, str]] = {}
    checks: dict[str, str] = {}
    breach_sources: dict[str, set[str]] = {}
    incomplete_breach_sources: set[str] = set()
    checked_breach_sources: set[str] = set()

    email_data = data.get("osint_email")
    if isinstance(email_data, dict):
        results = email_data.get("results", {})
        accounts = results.get("accounts", []) if isinstance(results, dict) else []
        for item in accounts:
            if not isinstance(item, dict):
                continue
            status = str(item.get("status", "")).upper()
            _record_check(checks, "email_account", item.get("service"), status)
            if status in {"FOUND", "POSSIBLE"}:
                _record_finding(findings, "email_account", item.get("service"), status)

        breach_items = results.get("breaches", []) if isinstance(results, dict) else []
        for item in breach_items:
            if not isinstance(item, dict):
                continue
            service = item.get("service")
            source = service.strip().casefold() if isinstance(service, str) else ""
            status = str(item.get("status", "")).upper()
            names = item.get("breaches")
            if source:
                if status == "NOT_FOUND" or (
                    status == "FOUND" and isinstance(names, list) and names
                    and all(isinstance(name, str) and name.strip() for name in names)
                ):
                    checked_breach_sources.add(source)
                else:
                    incomplete_breach_sources.add(source)
            if status == "FOUND" and isinstance(names, list):
                for name in names:
                    _record_finding(breaches, "breach", name, "FOUND")
                    if source and isinstance(name, str) and name.strip():
                        breach_sources.setdefault(_finding_key("breach", name), set()).add(source)

    username_data = data.get("osint_username")
    if isinstance(username_data, dict):
        target = str(username_data.get("target") or "").strip()
        for item in username_data.get("results", []):
            if not isinstance(item, dict):
                continue
            status = str(item.get("status", "")).upper()
            queried_username = str(item.get("queried_username") or target).strip()
            query_hash = _hash_value(queried_username) if queried_username != target else ""
            if item.get("found") and status in {"", "FOUND"}:
                status = "UNRELIABLE" if item.get("reliability") == "unreliable" else "FOUND"
                _record_finding(findings, "username_profile", item.get("platform"), status, query_hash)
            _record_check(checks, "username_profile", item.get("platform"), status, query_hash)

    return (
        sorted(findings.values(), key=lambda item: item["key"]),
        sorted(breaches.values(), key=lambda item: item["key"]),
        checks,
        {key: sorted(sources) for key, sources in breach_sources.items()},
        sorted(checked_breach_sources - incomplete_breach_sources),
    )


def normalize_scan_snapshot(data: dict[str, Any]) -> dict[str, Any]:
    findings, breaches, checks, breach_sources, checked_breach_sources = _normalize_findings(data)
    scope_parts: list[str] = []
    profile = normalize_scan_profile(
        data.get("scan_profile", data.get("profile", DEFAULT_SCAN_PROFILE))
    )

    email_data = data.get("osint_email")
    if isinstance(email_data, dict):
        scope_parts.append(f"email:{_hash_value(str(email_data.get('target', '')), casefold=True)}")

    username_data = data.get("osint_username")
    if isinstance(username_data, dict):
        scope_parts.append(f"username:{_hash_value(str(username_data.get('target', '')))}")

    scope_id = hashlib.sha256("|".join(sorted(scope_parts)).encode("utf-8")).hexdigest()
    risk = data.get("risk", {})
    return {
        "version": HISTORY_VERSION,
        "timestamp": _utc_now(),
        "profile": profile,
        "scope": sorted(scope_parts),
        "scope_id": scope_id,
        "findings": findings,
        "finding_checks": checks,
        "breaches": breaches,
        "breach_sources": breach_sources,
        "checked_breach_sources": checked_breach_sources,
        "risk": {
            "score": int(risk.get("score", 0)),
            "level": str(risk.get("level", "LOW")),
        },
    }


def _decode_snapshot(payload: bytes, scope_id: str) -> dict[str, Any]:
    item = json.loads(payload.decode("utf-8"))
    if not isinstance(item, dict) or item.get("scope_id") != scope_id:
        raise ValueError("Snapshot is not an object for this scope")
    if any(not isinstance(item.get(key), list) for key in ("findings", "breaches")):
        raise ValueError("Invalid snapshot findings or breaches")
    risk = item.get("risk")
    if not isinstance(risk, dict) or type(risk.get("score")) is not int:
        raise ValueError("Invalid snapshot risk score")
    sources = item.get("breach_sources", {})
    if not isinstance(sources, dict) or any(
        not isinstance(value, list) or any(not isinstance(source, str) for source in value)
        for value in sources.values()
    ):
        raise ValueError("Invalid snapshot breach sources")
    return item


def _read_snapshots(snapshot_path: Path) -> tuple[list[dict[str, Any]], bool]:
    snapshots: list[dict[str, Any]] = []
    corrupted = False
    try:
        with snapshot_path.open("rb") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    snapshots.append(_decode_snapshot(line, snapshot_path.stem))
                except (ValueError, RecursionError):
                    corrupted = True
    except FileNotFoundError:
        return [], False
    return snapshots, corrupted


def _append_snapshot(
    snapshot_path: Path,
    snapshot: dict[str, Any],
    previous_snapshots: list[dict[str, Any]],
    *,
    replace_corrupted: bool = False,
) -> None:
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    records = [*previous_snapshots, snapshot]
    payload = "".join(json.dumps(record, sort_keys=True) + "\n" for record in records)
    if replace_corrupted:
        archive = snapshot_path.with_suffix(f".corrupt-{uuid4().hex}.jsonl")
        write_atomic(archive, snapshot_path.read_bytes())
    write_atomic(snapshot_path, payload.encode("utf-8"))


def _index_findings(items: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    indexed = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status", "")).upper()
        category = item.get("category")
        if isinstance(category, str) and status in FINDING_STRENGTH:
            query_hash = item.get("query_hash", "")
            _record_finding(indexed, category, item.get("label"), status,
                            query_hash if isinstance(query_hash, str) else "")
    return indexed


def _diff_entries(previous_items, current_items):
    previous_map = _index_findings(previous_items)
    current_map = _index_findings(current_items)

    new_items = [current_map[key] for key in sorted(current_map.keys() - previous_map.keys())]
    resolved_items = [previous_map[key] for key in sorted(previous_map.keys() - current_map.keys())]
    unchanged_items, changed_items = [], []
    for key in sorted(current_map.keys() & previous_map.keys()):
        current = current_map[key]
        previous_status = previous_map[key]["status"]
        if previous_status == current["status"]:
            unchanged_items.append(current)
        else:
            changed_items.append({**current, "previous_status": previous_status})
    return new_items, resolved_items, unchanged_items, changed_items


def build_scan_diff(
    previous_snapshot: dict[str, Any] | None,
    current_snapshot: dict[str, Any],
) -> dict[str, Any]:
    if previous_snapshot is None:
        return {
            "available": False,
            "status": "first_scan",
            "message": "No previous matching scan in local history.",
        }

    new_findings, missing_findings, unchanged_findings, changed_findings = _diff_entries(
        list(previous_snapshot.get("findings", [])),
        list(current_snapshot.get("findings", [])),
    )
    resolved_findings, unverified_findings = [], []
    checks = current_snapshot.get("finding_checks", {})
    for item in missing_findings:
        status = checks.get(item["key"], "NOT_CHECKED")
        legacy_username = item["category"] == "username_profile" and "finding_checks" not in previous_snapshot
        if status == "NOT_FOUND" and not legacy_username:
            resolved_findings.append(item)
        elif legacy_username and status == "NOT_FOUND":
            unverified_findings.append({**item, "current_status": "PREVIOUS_QUERY_UNRECORDED"})
        else:
            unverified_findings.append({**item, "current_status": status})

    new_breaches, missing_breaches, unchanged_breaches, _ = _diff_entries(
        list(previous_snapshot.get("breaches", [])),
        list(current_snapshot.get("breaches", [])),
    )

    removed_breaches, unverified_breaches = [], []
    previous_sources = previous_snapshot.get("breach_sources", {})
    checked_sources = set(current_snapshot.get("checked_breach_sources", []))
    for item in missing_breaches:
        sources = previous_sources.get(item["key"], [])
        if sources and checked_sources.issuperset(sources):
            removed_breaches.append(item)
        else:
            unverified_breaches.append(item)

    previous_risk = previous_snapshot.get("risk", {})
    current_risk = current_snapshot.get("risk", {})
    previous_score = int(previous_risk.get("score", 0))
    current_score = int(current_risk.get("score", 0))
    change = current_score - previous_score
    direction = "up" if change > 0 else "down" if change < 0 else "same"
    previous_profile = str(previous_snapshot.get("profile", DEFAULT_SCAN_PROFILE))
    current_profile = str(current_snapshot.get("profile", DEFAULT_SCAN_PROFILE))
    profile_mismatch = previous_profile != current_profile

    diff = {
        "available": True,
        "status": "ok",
        "previous": {
            "timestamp": previous_snapshot.get("timestamp", ""),
            "profile": previous_profile,
            "risk": {
                "score": previous_score,
                "level": str(previous_risk.get("level", "LOW")),
            },
        },
        "current": {
            "timestamp": current_snapshot.get("timestamp", ""),
            "profile": current_profile,
            "risk": {
                "score": current_score,
                "level": str(current_risk.get("level", "LOW")),
            },
        },
        "risk_change": {
            "value": change,
            "direction": direction,
        },
        "new_findings": new_findings,
        "resolved_findings": resolved_findings,
        "unverified_findings": unverified_findings,
        "unchanged_findings": unchanged_findings,
        "changed_findings": changed_findings,
        "new_breaches": new_breaches,
        "removed_breaches": removed_breaches,
        "unverified_breaches": unverified_breaches,
        "unchanged_breaches": unchanged_breaches,
    }
    if profile_mismatch:
        diff["profile_mismatch"] = True
        diff["coverage_warning"] = (
            "Diff coverage differs because the previous and current scans used different profiles."
        )
    return diff


def save_and_diff_scan(
    data: dict[str, Any],
    *,
    enabled: bool = True,
    history_dir: Path | None = None,
) -> dict[str, Any]:
    if not enabled:
        return {
            "enabled": False,
            "available": False,
            "status": "disabled",
            "message": "Local scan history is disabled for this run.",
        }

    snapshot = normalize_scan_snapshot(data)
    root = history_dir or get_history_dir()
    snapshot_path = _snapshot_file(snapshot["scope_id"], root)
    try:
        with _history_lock(root):
            previous_snapshots, corrupted = _read_snapshots(snapshot_path)
            previous_snapshot = previous_snapshots[-1] if previous_snapshots else None
            diff = build_scan_diff(previous_snapshot, snapshot)
            if corrupted:
                diff["status"] = "recovered" if previous_snapshot else "corrupted"
                diff["history_warning"] = (
                    "Damaged history records were skipped and the original file was archived."
                )
                if previous_snapshot is None:
                    diff["message"] = diff["history_warning"] + " No usable previous scan was found."

            _append_snapshot(snapshot_path, snapshot, previous_snapshots, replace_corrupted=corrupted)
    except OSError as exc:
        safe_log(LOGGER, logging.WARNING, "Failed to access local scan history at %s: %s", snapshot_path, exc)
        return {
            "enabled": True,
            "available": False,
            "status": "storage_error",
            "message": "Local scan history could not be accessed for this run.",
            "snapshot_path": str(snapshot_path),
        }
    diff["enabled"] = True
    diff["snapshot_path"] = str(snapshot_path)
    return diff
