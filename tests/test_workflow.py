from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ibm_dph_plugin.create_product import create_data_product, generate_sql
from ibm_dph_plugin.publish_product import build_publish_payload, map_payload_to_tool
from ibm_dph_plugin.review_product import review_contract_path


class WorkflowTests(unittest.TestCase):
    def test_generate_sql_for_invoice_pattern(self) -> None:
        sql = generate_sql(
            "invoice_collection_risk_14d",
            "Create a new DPH data product called invoice_collection_risk_14d that estimates unpaid invoices due in the next 14 days.",
        )
        self.assertIn("SUM(invoice_amount)", sql)
        self.assertIn("CURRENT_DATE + 14", sql)

    def test_review_flags_draft_contract(self) -> None:
        result = review_contract_path(Path("contracts/invoice_collection_risk_14d.yaml"))
        self.assertEqual(result.readiness, "needs_changes")
        self.assertTrue(any("not approved" in gap for gap in result.gaps))

    def test_build_publish_payload_includes_sql(self) -> None:
        payload = build_publish_payload(Path("contracts/invoice_collection_risk_14d.yaml"), "dev")
        self.assertEqual(payload["environment"], "dev")
        self.assertIn("sql", payload)
        self.assertTrue(payload["sql"].strip().startswith("SELECT"))

    def test_map_payload_to_tool_aliases(self) -> None:
        tool = {
            "name": "publish_data_product",
            "inputSchema": {
                "properties": {
                    "product_name": {"type": "string"},
                    "query_sql": {"type": "string"},
                    "target_environment": {"type": "string"},
                    "contract": {"type": "object"},
                }
            },
        }
        payload = {
            "name": "invoice_collection_risk_14d",
            "sql": "SELECT 1",
            "environment": "dev",
        }
        mapped = map_payload_to_tool(tool, payload)
        self.assertEqual(mapped["product_name"], "invoice_collection_risk_14d")
        self.assertEqual(mapped["query_sql"], "SELECT 1")
        self.assertEqual(mapped["target_environment"], "dev")
        self.assertIn("contract", mapped)

    def test_create_data_product_detects_duplicate_without_force(self) -> None:
        with self.assertRaises(ValueError):
            create_data_product(
                "Create a new DPH data product called invoice_collection_risk_14d that estimates unpaid invoices due in the next 14 days."
            )

    def test_create_data_product_writes_files_when_forced(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            contracts_dir = tmp_path / "contracts"
            metrics_dir = tmp_path / "metrics"
            template_path = Path("templates/metric_contract.yaml")
            with patch("ibm_dph_plugin.create_product.CONTRACTS_DIR", contracts_dir), patch(
                "ibm_dph_plugin.create_product.METRICS_DIR", metrics_dir
            ), patch("ibm_dph_plugin.contracts.CONTRACTS_DIR", contracts_dir), patch(
                "ibm_dph_plugin.contracts.METRICS_DIR", metrics_dir
            ):
                payload = create_data_product(
                    "Create a new DPH data product called revenue_risk_7d that estimates unpaid invoices due in the next 7 days.",
                    force=True,
                )
            self.assertTrue(Path(payload["contract_path"]).exists())
            self.assertTrue(Path(payload["sql_path"]).exists())


if __name__ == "__main__":
    unittest.main()
