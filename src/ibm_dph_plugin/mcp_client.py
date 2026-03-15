from __future__ import annotations

import json
import os
import select
import subprocess
import time
from pathlib import Path
from typing import Any

from .contracts import load_yaml


class McpProtocolError(RuntimeError):
    pass


class OfflineMcpClient:
    def __init__(self, tools: list[dict[str, Any]] | None = None) -> None:
        self._tools = tools or [
            {
                "name": "publish_data_product",
                "description": "Offline demo publish tool.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "contract": {"type": "object"},
                        "environment": {"type": "string"},
                        "sql": {"type": "string"},
                    },
                },
            }
        ]

    def close(self) -> None:
        return None

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if method == "initialize":
            return {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "offline-mcp-demo", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            }
        if method == "tools/list":
            return {"tools": self._tools}
        if method == "tools/call":
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {
                                "mode": "offline_demo",
                                "tool_name": (params or {}).get("name"),
                                "arguments": (params or {}).get("arguments", {}),
                                "registered": True,
                                "endpoint_status": "simulated",
                            },
                            sort_keys=True,
                        ),
                    }
                ]
            }
        raise McpProtocolError(f"Unsupported offline MCP method: {method}")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        return None


class StdioMcpClient:
    def __init__(
        self,
        command: list[str],
        env: dict[str, str] | None = None,
        request_timeout_seconds: float = 15.0,
    ) -> None:
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        self._next_id = 1
        self._request_timeout_seconds = request_timeout_seconds

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()

    def _write_message(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("utf-8")
        assert self._process.stdin is not None
        self._process.stdin.write(header + body)
        self._process.stdin.flush()

    def _read_message(self, deadline: float) -> dict[str, Any]:
        assert self._process.stdout is not None
        header_bytes = b""
        while b"\r\n\r\n" not in header_bytes:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise McpProtocolError("Timed out waiting for MCP response headers.")
            ready, _, _ = select.select([self._process.stdout], [], [], remaining)
            if not ready:
                raise McpProtocolError("Timed out waiting for MCP response headers.")
            chunk = self._process.stdout.read(1)
            if not chunk:
                stderr = b""
                if self._process.stderr is not None:
                    stderr = self._process.stderr.read() or b""
                raise McpProtocolError(f"MCP server closed unexpectedly: {stderr.decode('utf-8', errors='ignore')}")
            header_bytes += chunk
        header_text, _, _ = header_bytes.partition(b"\r\n\r\n")
        headers = header_text.decode("utf-8").split("\r\n")
        content_length = None
        for line in headers:
            if line.lower().startswith("content-length:"):
                content_length = int(line.split(":", 1)[1].strip())
                break
        if content_length is None:
            raise McpProtocolError("Missing Content-Length header from MCP server.")
        remaining = deadline - time.time()
        if remaining <= 0:
            raise McpProtocolError("Timed out waiting for MCP response body.")
        ready, _, _ = select.select([self._process.stdout], [], [], remaining)
        if not ready:
            raise McpProtocolError("Timed out waiting for MCP response body.")
        body = self._process.stdout.read(content_length)
        return json.loads(body.decode("utf-8"))

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        request_id = self._next_id
        self._next_id += 1
        self._write_message(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params or {},
            }
        )
        deadline = time.time() + self._request_timeout_seconds
        while time.time() < deadline:
            message = self._read_message(deadline)
            if message.get("id") == request_id:
                if "error" in message:
                    raise McpProtocolError(str(message["error"]))
                return message.get("result", {})
        raise McpProtocolError(f"Timed out waiting for MCP response to {method}.")

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self._write_message({"jsonrpc": "2.0", "method": method, "params": params or {}})


def load_mcp_server_config(config_path: Path) -> tuple[list[str], dict[str, str]]:
    config = load_yaml(config_path)
    servers = config.get("mcpServers", {})
    wxdi = servers.get("wxdi")
    if not wxdi:
        raise ValueError("Missing mcpServers.wxdi configuration.")
    command = [wxdi["command"], *wxdi.get("args", [])]
    raw_env = wxdi.get("env", {})
    missing = []
    resolved: dict[str, str] = {}
    for key, value in raw_env.items():
        if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            env_name = value[2:-1]
            default_value = None
            if ":-" in env_name:
                env_name, default_value = env_name.split(":-", 1)
            env_value = os.environ.get(env_name, default_value)
            if env_value is None:
                missing.append(env_name)
            else:
                resolved[key] = env_value
        else:
            resolved[key] = str(value)
    if missing:
        raise ValueError(f"Missing MCP environment variables: {', '.join(sorted(missing))}")
    env = os.environ.copy()
    env.update(resolved)
    return command, env


def initialize_and_list_tools(client: StdioMcpClient) -> list[dict[str, Any]]:
    client.request(
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "clientInfo": {"name": "ibm-dph-plugin", "version": "0.2.0"},
            "capabilities": {},
        },
    )
    client.notify("notifications/initialized")
    result = client.request("tools/list")
    return result.get("tools", [])


def diagnose_mcp_server(
    config_path: Path,
    timeout_seconds: float,
    offline: bool = False,
) -> dict[str, Any]:
    command = ["offline-demo"]
    if offline:
        client: StdioMcpClient | OfflineMcpClient = OfflineMcpClient()
    else:
        command, env = load_mcp_server_config(config_path)
        client = StdioMcpClient(
            command,
            env=env,
            request_timeout_seconds=timeout_seconds,
        )
    try:
        initialize_result = client.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "clientInfo": {"name": "ibm-dph-plugin", "version": "0.2.0"},
                "capabilities": {},
            },
        )
        client.notify("notifications/initialized")
        tools_result = client.request("tools/list")
        return {
            "command": command,
            "mode": "offline_demo" if offline else "stdio",
            "initialize_result": initialize_result,
            "tools_result": tools_result,
        }
    finally:
        client.close()
