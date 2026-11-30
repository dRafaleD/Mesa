import json
import tempfile
import unittest
from pathlib import Path

from utils.asset_inventory import compare_inventory_files, reconcile_inventory


def make_report(names=None, status="FOUND"):
    return {"domain_research": {
        "domain": "example.org",
        "checked_at": "2026-01-01T00:00:00+00:00",
        "dns": {"A": {"status": "FOUND", "records": ["192.0.2.10"]}},
        "security": {"Certificate transparency": {"status": status, "names": names or []}},
    }}


class AssetInventoryTests(unittest.TestCase):
    def test_reconciles_scoped_names_and_keeps_unobserved_assets(self):
        inventory = {"domain": "EXAMPLE.ORG.", "assets": ["example.org", "App.Example.org.", "gone.example.org"]}
        report = make_report(["app.example.org", "app.example.org", "new.example.org",
                              "notexample.org", "app.example.org.example.net", "*.example.org"])
        result = reconcile_inventory(inventory, report)
        self.assertEqual(result["counts"], {"listed_observed": 2, "listed_unobserved": 1, "record_only": 1})
        self.assertEqual(result["coverage"]["ignored_certificate_names"], 3)
        rows = {row["host"]: row for row in result["assets"]}
        self.assertEqual(rows["gone.example.org"]["evidence"], [])
        self.assertEqual(rows["new.example.org"]["evidence"][0]["kind"], "certificate_log")
        self.assertEqual(rows["example.org"]["evidence"][0]["kind"], "dns_a")

    def test_unavailable_certificate_data_does_not_confirm_names(self):
        report = make_report(["test.example.org"], status="UNKNOWN")
        result = reconcile_inventory({"domain": "example.org", "assets": ["test.example.org"]}, report)
        self.assertEqual(result["coverage"]["certificate_log_status"], "UNKNOWN")
        self.assertEqual(result["counts"]["listed_unobserved"], 1)
        self.assertEqual(result["assets"][1]["status"], "listed_unobserved")

    def test_scope_mismatches_are_rejected(self):
        with self.assertRaises(ValueError):
            reconcile_inventory({"domain": "example.org", "assets": ["example.net"]}, make_report())
        with self.assertRaises(ValueError):
            reconcile_inventory({"domain": "example.net", "assets": []}, make_report())

    def test_comparison_accepts_saved_json_and_rejects_invalid_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp, "inventory.json")
            report = Path(tmp, "report.json")
            inventory.write_text(json.dumps({"domain": "example.org", "assets": []}), encoding="utf8")
            report.write_text(json.dumps(make_report()), encoding="utf8")
            self.assertEqual(compare_inventory_files(inventory, report)["counts"]["record_only"], 1)
            report.write_text("[]", encoding="utf8")
            with self.assertRaises(ValueError):
                compare_inventory_files(inventory, report)
