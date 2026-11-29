import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from utils.atomic_write import write_atomic
from utils.display import print_scan_diff
from utils.history import (
    _history_lock,
    build_scan_diff,
    clear_scan_history,
    normalize_scan_snapshot,
    save_and_diff_scan,
)
from utils.reporter import export_to_html, export_to_json


def email_payload(
    *,
    target: str = "owner@example.test",
    accounts: list[dict] | None = None,
    breaches: list[dict] | None = None,
    risk_score: int = 0,
    risk_level: str = "LOW",
    scan_profile: str = "standard",
) -> dict:
    return {
        "scan_profile": scan_profile,
        "osint_email": {
            "target": target,
            "results": {
                "accounts": accounts or [],
                "breaches": breaches or [],
            },
        },
        "risk": {
            "score": risk_score,
            "level": risk_level,
            "reasons": [],
            "disclaimer": "test",
        },
    }


def username_payload(
    *,
    target: str = "test-user",
    results: list[dict] | None = None,
    risk_score: int = 0,
    risk_level: str = "LOW",
    scan_profile: str = "standard",
) -> dict:
    return {
        "scan_profile": scan_profile,
        "osint_username": {
            "target": target,
            "results": results or [],
        },
        "risk": {
            "score": risk_score,
            "level": risk_level,
            "reasons": [],
            "disclaimer": "test",
        },
    }


class HistoryTests(unittest.TestCase):
    def test_first_scan_has_no_previous_history(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                ),
                history_dir=Path(temp_dir),
            )

        self.assertTrue(result["enabled"])
        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "first_scan")

    def test_new_finding_is_detected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                email_payload(
                    accounts=[
                        {"service": "Gravatar", "status": "FOUND", "found": True},
                        {"service": "GitHub", "status": "POSSIBLE", "found": False},
                    ],
                    risk_score=14,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )

        self.assertTrue(result["available"])
        self.assertEqual(len(result["new_findings"]), 1)
        self.assertEqual(result["new_findings"][0]["label"], "GitHub")

    def test_upgrade_is_one_change_even_with_legacy_keys_and_duplicate_rows(self):
        previous = {
            "findings": [
                {"key": "email_account|POSSIBLE|GitHub", "category": "email_account",
                 "label": "GitHub", "status": "POSSIBLE"},
            ],
        }
        current = normalize_scan_snapshot(email_payload(accounts=[
            {"service": " github ", "status": "FOUND"},
            {"service": "GITHUB", "status": "POSSIBLE"},
        ]))

        result = build_scan_diff(previous, current)

        self.assertEqual(result["new_findings"], [])
        self.assertEqual(result["resolved_findings"], [])
        self.assertEqual([(r["previous_status"], r["status"]) for r in result["changed_findings"]],
                         [("POSSIBLE", "FOUND")])

    def test_stale_username_flag_does_not_create_a_finding(self):
        snapshot = normalize_scan_snapshot(username_payload(results=[
            {"platform": "GitHub", "status": "unknown", "found": True},
            {"platform": "Reddit", "found": True},
        ]))
        self.assertEqual([r["label"] for r in snapshot["findings"]], ["Reddit"])

    def test_resolved_finding_is_detected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    accounts=[
                        {"service": "Gravatar", "status": "FOUND", "found": True},
                        {"service": "GitHub", "status": "POSSIBLE", "found": False},
                    ],
                    risk_score=14,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                email_payload(
                    accounts=[
                        {"service": "Gravatar", "status": "FOUND", "found": True},
                        {"service": "GitHub", "status": "NOT_FOUND", "found": False},
                    ],
                    risk_score=10,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )

        self.assertEqual(len(result["resolved_findings"]), 1)
        self.assertEqual(result["resolved_findings"][0]["label"], "GitHub")

    def test_unavailable_or_skipped_checks_do_not_resolve_prior_findings(self):
        previous = normalize_scan_snapshot(username_payload(results=[
            {"platform": name, "status": "found", "found": True}
            for name in ("Reddit", "GitHub", "GitLab")
        ]))
        current = normalize_scan_snapshot(username_payload(results=[
            {"platform": "Reddit", "status": "not_found"},
            {"platform": "GITHUB", "status": "not_found"},
            {"platform": "github", "status": "error"},
        ]))

        result = build_scan_diff(previous, current)

        self.assertEqual([r["label"] for r in result["resolved_findings"]], ["Reddit"])
        self.assertEqual({r["label"]: r["current_status"] for r in result["unverified_findings"]},
                         {"GitHub": "ERROR", "GitLab": "NOT_CHECKED"})

    def test_other_handle_at_same_platform_cannot_resolve_prior_match(self):
        previous = normalize_scan_snapshot(username_payload(results=[
            {"platform": "GitHub", "queried_username": "other-handle", "status": "found", "found": True},
        ]))
        current = normalize_scan_snapshot(username_payload(results=[
            {"platform": "GitHub", "queried_username": "test-user", "status": "not_found"},
        ]))

        result = build_scan_diff(previous, current)

        self.assertEqual(result["resolved_findings"], [])
        self.assertEqual(result["unverified_findings"][0]["current_status"], "NOT_CHECKED")
        self.assertNotIn("other-handle", json.dumps(previous))

    def test_unchanged_finding_is_detected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            baseline = username_payload(
                results=[{"platform": "Reddit", "status": "found", "found": True}],
                risk_score=4,
                risk_level="LOW",
            )
            save_and_diff_scan(baseline, history_dir=history_dir)
            result = save_and_diff_scan(baseline, history_dir=history_dir)

        self.assertEqual(len(result["unchanged_findings"]), 1)
        self.assertEqual(result["unchanged_findings"][0]["label"], "Reddit")

    def test_breach_changes_are_detected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    breaches=[
                        {
                            "service": "Have I Been Pwned",
                            "status": "FOUND",
                            "found": True,
                            "breaches": ["OldBreach"],
                        }
                    ],
                    risk_score=18,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                email_payload(
                    breaches=[
                        {
                            "service": "Have I Been Pwned",
                            "status": "FOUND",
                            "found": True,
                            "breaches": ["NewBreach"],
                        }
                    ],
                    risk_score=18,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )

        self.assertEqual([item["label"] for item in result["new_breaches"]], ["NewBreach"])
        self.assertEqual([item["label"] for item in result["removed_breaches"]], ["OldBreach"])

    def test_breach_removal_requires_rechecking_its_original_sources(self):
        previous = normalize_scan_snapshot(email_payload(breaches=[
            {"service": "First", "status": "FOUND", "breaches": ["ExampleBreach"]},
            {"service": "Second", "status": "FOUND", "breaches": [" examplebreach "]},
        ]))
        current = normalize_scan_snapshot(email_payload(breaches=[
            {"service": "FIRST", "status": "NOT_FOUND"},
            {"service": "Second", "status": "ERROR"},
        ]))
        result = build_scan_diff(previous, current)
        self.assertEqual(result["removed_breaches"], [])
        self.assertEqual([r["label"] for r in result["unverified_breaches"]], ["ExampleBreach"])

        del previous["breach_sources"]
        current = normalize_scan_snapshot(email_payload(breaches=[
            {"service": "First", "status": "NOT_FOUND"},
            {"service": "Second", "status": "NOT_FOUND"},
        ]))
        legacy_result = build_scan_diff(previous, current)
        self.assertEqual(legacy_result["removed_breaches"], [])
        self.assertEqual(len(legacy_result["unverified_breaches"]), 1)

    def test_risk_score_change_is_detected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                username_payload(
                    results=[{"platform": "Reddit", "status": "found", "found": True}],
                    risk_score=67,
                    risk_level="HIGH",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                username_payload(
                    results=[],
                    risk_score=48,
                    risk_level="MEDIUM",
                ),
                history_dir=history_dir,
            )

        self.assertEqual(result["previous"]["risk"]["score"], 67)
        self.assertEqual(result["current"]["risk"]["score"], 48)
        self.assertEqual(result["risk_change"]["value"], -19)
        self.assertEqual(result["risk_change"]["direction"], "down")

    def test_disabled_history_skips_storage_and_diff(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            result = save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                ),
                enabled=False,
                history_dir=history_dir,
            )

            snapshot_dir = history_dir / "snapshots"

        self.assertFalse(result["enabled"])
        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "disabled")
        self.assertFalse(snapshot_dir.exists())

    def test_clear_history_removes_local_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )
            result = clear_scan_history(history_dir)

        self.assertTrue(result["cleared"])
        self.assertEqual(result["removed_files"], 1)

    def test_history_clear_reports_partial_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            blocked = Path(save_and_diff_scan(email_payload(), history_dir=history_dir)["snapshot_path"])
            removable = blocked.with_name("older.jsonl")
            removable.write_bytes(b"older backup")
            unlink = Path.unlink

            def unlink_unless_blocked(path):
                if path == blocked:
                    raise PermissionError("in use")
                unlink(path)

            with patch.object(Path, "unlink", unlink_unless_blocked):
                result = clear_scan_history(history_dir)

            self.assertEqual(result["removed_files"], 1)
            self.assertFalse(result["cleared"])
            self.assertTrue(blocked.exists())
            self.assertFalse(removable.exists())

    def test_busy_history_rejects_writes_and_clear_until_lock_is_released(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            first = save_and_diff_scan(email_payload(risk_score=14), history_dir=history_dir)
            snapshot_path = Path(first["snapshot_path"])
            original = snapshot_path.read_bytes()

            with _history_lock(history_dir):
                failed = save_and_diff_scan(email_payload(risk_score=30), history_dir=history_dir)
                clear = clear_scan_history(history_dir)
                self.assertEqual(failed["status"], "storage_error")
                self.assertFalse(clear["cleared"])
                self.assertEqual(snapshot_path.read_bytes(), original)

            retry = save_and_diff_scan(email_payload(risk_score=30), history_dir=history_dir)
            self.assertEqual(retry["previous"]["risk"]["score"], 14)
            self.assertTrue(clear_scan_history(history_dir)["cleared"])
            self.assertFalse(snapshot_path.exists())

    def test_corrupted_history_data_is_reset_safely(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            first = email_payload(
                accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                risk_score=10,
                risk_level="LOW",
            )
            initial = save_and_diff_scan(first, history_dir=history_dir)
            snapshot_path = Path(initial["snapshot_path"])
            snapshot_path.write_text("{not-json", encoding="utf-8")

            result = save_and_diff_scan(first, history_dir=history_dir)
            archived = list(snapshot_path.parent.glob("*.corrupt-*.jsonl"))

        self.assertFalse(result["available"])
        self.assertEqual(result["status"], "corrupted")
        self.assertTrue(archived)

    def test_recovers_previous_records_on_both_sides_of_corruption(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            payload = email_payload(risk_score=14)
            first = save_and_diff_scan(payload, history_dir=history_dir)
            snapshot_path = Path(first["snapshot_path"])
            first_row = snapshot_path.read_bytes()
            middle = normalize_scan_snapshot(email_payload(risk_score=30))
            broken = first_row + b"invalid JSON\n" + json.dumps(middle).encode("utf-8") + b"\n{partial"
            snapshot_path.write_bytes(broken)

            result = save_and_diff_scan(payload, history_dir=history_dir)
            rows = [json.loads(line) for line in snapshot_path.read_bytes().splitlines()]
            archives = list(snapshot_path.parent.glob("*.corrupt-*.jsonl"))

            self.assertEqual([row["risk"]["score"] for row in rows], [14, 30, 14])
            self.assertEqual(len(archives), 1)
            self.assertEqual(archives[0].read_bytes(), broken)
        self.assertEqual(result["status"], "recovered")
        self.assertTrue(result["available"])
        self.assertEqual(result["previous"]["risk"]["score"], 30)

    def test_failed_history_replace_leaves_original_readable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            payload = email_payload(risk_score=14)
            first = save_and_diff_scan(payload, history_dir=history_dir)
            snapshot_path = Path(first["snapshot_path"])
            original = snapshot_path.read_bytes() + b"{partial"
            snapshot_path.write_bytes(original)

            def fail_replacement(path, data):
                if path == snapshot_path:
                    raise OSError("disk full")
                write_atomic(path, data)

            with patch("utils.history.write_atomic", side_effect=fail_replacement):
                failed = save_and_diff_scan(email_payload(risk_score=30), history_dir=history_dir)

            self.assertEqual(failed["status"], "storage_error")
            self.assertEqual(snapshot_path.read_bytes(), original)
            retry = save_and_diff_scan(email_payload(risk_score=30), history_dir=history_dir)
            self.assertEqual(retry["previous"]["risk"]["score"], 14)
            self.assertEqual(len(snapshot_path.read_bytes().splitlines()), 2)

    def test_valid_json_with_invalid_snapshot_shape_is_corrupted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            payload = email_payload()
            first = save_and_diff_scan(payload, history_dir=history_dir)
            snapshot_path = Path(first["snapshot_path"])
            invalid = normalize_scan_snapshot(payload)
            invalid["risk"] = {"score": None}
            snapshot_path.write_text(json.dumps(invalid), encoding="utf-8")

            result = save_and_diff_scan(payload, history_dir=history_dir)

        self.assertEqual(result["status"], "corrupted")

    def test_history_read_failure_does_not_overwrite_the_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            payload = email_payload()
            first = save_and_diff_scan(payload, history_dir=history_dir)
            snapshot_path = Path(first["snapshot_path"])
            original = snapshot_path.read_bytes()

            with patch("utils.history._read_snapshots", side_effect=PermissionError):
                result = save_and_diff_scan(payload, history_dir=history_dir)

            self.assertEqual(snapshot_path.read_bytes(), original)
            self.assertFalse(list(snapshot_path.parent.glob("*.corrupt-*.jsonl")))
        self.assertEqual(result["status"], "storage_error")

    def test_manual_unknown_and_errors_are_not_marked_resolved(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    accounts=[
                        {"service": "ManualOnly", "status": "MANUAL", "found": False},
                        {"service": "UnknownOnly", "status": "UNKNOWN", "found": False},
                    ],
                    risk_score=0,
                    risk_level="LOW",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                email_payload(accounts=[], risk_score=0, risk_level="LOW"),
                history_dir=history_dir,
            )

        self.assertEqual(result["resolved_findings"], [])

    def test_profile_mismatch_is_reported_in_diff(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            history_dir = Path(temp_dir)
            save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                    scan_profile="standard",
                ),
                history_dir=history_dir,
            )
            result = save_and_diff_scan(
                email_payload(
                    accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                    risk_score=10,
                    risk_level="LOW",
                    scan_profile="quick",
                ),
                history_dir=history_dir,
            )

        self.assertTrue(result["profile_mismatch"])
        self.assertIn("different profiles", result["coverage_warning"])


class HistoryReportTests(unittest.TestCase):
    def test_report_includes_scan_diff(self):
        payload = {
            **email_payload(
                accounts=[{"service": "Gravatar", "status": "FOUND", "found": True}],
                risk_score=48,
                risk_level="MEDIUM",
                scan_profile="quick",
            ),
            "scan_history": {
                "enabled": True,
                "available": True,
                "status": "recovered",
                "history_warning": "Damaged history <records> were skipped.",
                "previous": {"risk": {"score": 67, "level": "HIGH"}, "profile": "standard"},
                "current": {"risk": {"score": 48, "level": "MEDIUM"}, "profile": "quick"},
                "profile_mismatch": True,
                "coverage_warning": "Diff coverage differs because the previous and current scans used different profiles.",
                "risk_change": {"value": -19, "direction": "down"},
                "new_findings": [{"label": "GitLab", "status": "FOUND"}],
                "resolved_findings": [{"label": "GitHub", "status": "POSSIBLE"}],
                "changed_findings": [{"label": "Example", "previous_status": "POSSIBLE", "status": "FOUND"}],
                "unverified_findings": [{"label": "<Site>", "status": "FOUND", "current_status": "NOT_CHECKED"}],
                "unverified_breaches": [{"label": "Example Breach"}],
                "unchanged_findings": [{"label": "Gravatar", "status": "FOUND"}],
                "new_breaches": [],
                "removed_breaches": [],
                "unchanged_breaches": [],
            },
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            json_path = Path(temp_dir) / "report.json"
            html_path = Path(temp_dir) / "report.html"
            export_to_json(payload, str(json_path))
            export_to_html(payload, str(html_path))
            json_report = json.loads(json_path.read_text(encoding="utf-8"))
            html_report = html_path.read_text(encoding="utf-8")

        self.assertIn("scan_history", json_report)
        self.assertEqual(json_report["scan_profile"], "quick")
        self.assertIn("Scan Diff", html_report)
        self.assertIn("Scan Profile", html_report)
        self.assertIn("Previous Risk:", html_report)
        self.assertIn("POSSIBLE → FOUND", html_report)
        self.assertIn("&lt;Site&gt;</td><td>NOT_CHECKED", html_report)
        self.assertIn("<li>Example Breach</li>", html_report)
        self.assertIn("Damaged history &lt;records&gt; were skipped.", html_report)

    def test_history_recovery_warning_is_visible_with_an_available_diff(self):
        with patch("utils.display.console") as console:
            print_scan_diff({
                "available": True,
                "status": "recovered",
                "history_warning": "Damaged history records were skipped.",
            })

        console.print.assert_any_call(
            "  Damaged history records were skipped.", style="yellow", markup=False,
        )


if __name__ == "__main__":
    unittest.main()
