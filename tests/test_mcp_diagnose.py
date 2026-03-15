from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from ibm_dph_plugin.mcp_client import diagnose_mcp_server


class FakeClient:
    def __init__(self, command, env=None, request_timeout_seconds=15.0):
        self.command = command
        self.env = env
        self.timeout = request_timeout_seconds
        self.notifications = []

    def request(self, method, params=None):
        if method == "initialize":
            return {"serverInfo": {"name": "fake", "version": "1.0.0"}}
        if method == "tools/list":
            return {"tools": [{"name": "publish_data_product"}]}
        raise AssertionError(f"Unexpected method: {method}")

    def notify(self, method, params=None):
        self.notifications.append((method, params or {}))

    def close(self):
        return None


class McpDiagnoseTests(unittest.TestCase):
    def test_diagnose_returns_raw_initialize_and_tools(self) -> None:
        with patch("ibm_dph_plugin.mcp_client.load_mcp_server_config", return_value=(["uvx", "server"], {"A": "B"})):
            with patch("ibm_dph_plugin.mcp_client.StdioMcpClient", FakeClient):
                result = diagnose_mcp_server(Path(".mcp.json"), timeout_seconds=7.0)

        self.assertEqual(result["command"], ["uvx", "server"])
        self.assertEqual(result["initialize_result"]["serverInfo"]["name"], "fake")
        self.assertEqual(result["tools_result"]["tools"][0]["name"], "publish_data_product")

    def test_offline_diagnose_returns_demo_payload(self) -> None:
        result = diagnose_mcp_server(Path(".mcp.json"), timeout_seconds=7.0, offline=True)
        self.assertEqual(result["mode"], "offline_demo")
        self.assertEqual(result["initialize_result"]["serverInfo"]["name"], "offline-mcp-demo")


if __name__ == "__main__":
    unittest.main()
