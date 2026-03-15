from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from ibm_dph_plugin.env_config import apply_env_file, load_env_file
from ibm_dph_plugin.github_automation import build_pr_preview
from ibm_dph_plugin.publish_product import publish_contract


class PortabilityTests(unittest.TestCase):
    def test_load_env_file_parses_export_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env.local"
            env_file.write_text(
                "export ALPHA='one'\nBETA=\"two\"\n# comment\n",
                encoding="utf-8",
            )
            loaded = load_env_file(env_file)
        self.assertEqual(loaded, {"ALPHA": "one", "BETA": "two"})

    def test_apply_env_file_sets_missing_vars(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env.local"
            env_file.write_text("export PORTABILITY_TEST='set'\n", encoding="utf-8")
            os.environ.pop("PORTABILITY_TEST", None)
            apply_env_file(env_file)
        self.assertEqual(os.environ.get("PORTABILITY_TEST"), "set")

    def test_build_pr_preview_without_git(self) -> None:
        os.environ["GITHUB_REPOSITORY"] = "geneazad/plugin"
        preview = build_pr_preview("demo/branch", "main", "title", "body")
        self.assertEqual(preview["mode"], "offline_preview")
        self.assertIn("/pull/new/demo/branch", preview["pull_url"])

    def test_offline_publish_returns_simulated_result(self) -> None:
        payload = publish_contract(
            Path("contracts/invoice_collection_risk_14d.yaml"),
            environment="dev",
            config_path=Path(".mcp.json"),
            offline=True,
        )
        self.assertEqual(payload["mode"], "offline_demo")
        self.assertEqual(payload["tool"], "publish_data_product")
