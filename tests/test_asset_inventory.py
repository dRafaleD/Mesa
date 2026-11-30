import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import main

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
        self.assertEqual(result["coverage"]["dns_address_status"], {"A": "FOUND", "AAAA": "NOT_RECORDED"})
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

    def test_csv_supports_bom_and_rejects_mixed_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp, "inventory.csv")
            report = Path(tmp, "report.json")
            report.write_text(json.dumps(make_report(["app.example.org"])), encoding="utf8")
            inventory.write_text("domain,hostname\nEXAMPLE.ORG.,app.example.org\n", encoding="utf-8-sig")
            result = compare_inventory_files(inventory, report)
            self.assertEqual(result["counts"]["listed_observed"], 1)
            inventory.write_text("domain,hostname\nexample.org,app.example.org\nexample.net,app.example.net\n",
                                 encoding="utf8")
            with self.assertRaises(ValueError):
                compare_inventory_files(inventory, report)

    def test_cli_exports_json_and_escaped_html_without_a_domain_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp, "inventory.json")
            report = Path(tmp, "report.json")
            output = Path(tmp, "result.html")
            inventory.write_text(json.dumps({"domain": "example.org", "assets": ["app.example.org"]}))
            data = make_report(["app.example.org"])
            data["domain_research"]["dns"]["A"]["source_url"] = "javascript:alert(1)"
            data["domain_research"]["checked_at"] = "<script>fixture</script>"
            report.write_text(json.dumps(data))
            base = ["inventory", str(inventory), str(report)]
            with patch("osint.domain_research.research_domain") as network:
                with redirect_stdout(io.StringIO()) as stdout, self.assertRaises(SystemExit) as exit_code:
                    main.main([*base, "--json"])
                self.assertEqual(exit_code.exception.code, 0)
                result = json.loads(stdout.getvalue())
                self.assertEqual(result["counts"]["listed_observed"], 1)
                self.assertEqual(result["source_checked_at"], "")
                with self.assertRaises(SystemExit) as exit_code:
                    main.main([*base, "--html", str(output), "--lang", "tr"])
                self.assertEqual(exit_code.exception.code, 0)
                network.assert_not_called()
            html = output.read_text(encoding="utf8")
            self.assertIn("Varlık envanteri karşılaştırması", html)
            self.assertIn("app.example.org", html)
            self.assertNotIn("javascript:", html)
            self.assertNotIn("<script>fixture", html)

    def test_desktop_uses_report_files_and_handles_cancellation(self):
        from gui.tabs.research import ResearchTabMixin

        window = Mock()
        with patch("gui.tabs.research.filedialog.askopenfilename", return_value=""), \
             patch("gui.tabs.research.compare_inventory_files") as compare:
            ResearchTabMixin._compare_asset_inventory(window)
            compare.assert_not_called()
        inventory = {"domain": "example.org", "assets": ["app.example.org"]}
        result = reconcile_inventory(inventory, make_report(["app.example.org"]))
        with patch("gui.tabs.research.filedialog.askopenfilename", side_effect=["inventory.json", "domain.json"]), \
             patch("gui.tabs.research.compare_inventory_files", return_value=result) as compare:
            ResearchTabMixin._compare_asset_inventory(window)
        compare.assert_called_once_with(Path("inventory.json"), Path("domain.json"))
        self.assertIn("app.example.org", window._show_document.call_args.args[1])
