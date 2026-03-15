from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .contracts import load_yaml, sql_path_for_contract
from .mcp_client import OfflineMcpClient, StdioMcpClient, initialize_and_list_tools, load_mcp_server_config
from .review_product import review_contract_path


TOOL_KEYWORDS = ("publish", "create", "register", "data_product", "data-product")
ALIASES = {
    "name": ("name", "product_name", "data_product_name"),
    "description": ("description", "summary"),
    "owner": ("owner", "owner_id"),
    "domain": ("domain", "domain_name"),
    "sharing_policy": ("sharing_policy", "policy", "access_policy"),
    "delivery_method": ("delivery_method", "delivery"),
    "metric_type": ("metric_type", "product_type"),
    "semantic_query": ("semantic_query", "query", "metric_query"),
    "endpoint": ("endpoint", "path", "api_path"),
    "environment": ("environment", "target_environment"),
    "sql": ("sql", "statement", "query_sql"),
}


def build_publish_payload(contract_path: Path, environment: str) -> dict[str, Any]:
    contract = load_yaml(contract_path)
    sql_path = sql_path_for_contract(contract)
    sql = sql_path.read_text(encoding="utf-8") if sql_path.exists() else ""
    return {
        **contract,
        "environment": environment,
        "sql": sql,
    }


def select_publish_tool(tools: list[dict[str, Any]], explicit_name: str | None = None) -> dict[str, Any]:
    if explicit_name:
        for tool in tools:
            if tool.get("name") == explicit_name:
                return tool
        raise ValueError(f"Tool {explicit_name!r} was not returned by tools/list.")

    for tool in tools:
        name = tool.get("name", "").lower()
        if any(keyword in name for keyword in TOOL_KEYWORDS):
            return tool
    available = ", ".join(tool.get("name", "<unnamed>") for tool in tools)
    raise ValueError(f"No publish-like MCP tool found. Available tools: {available}")


def map_payload_to_tool(tool: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    schema = tool.get("inputSchema", {})
    properties = schema.get("properties", {})
    mapped: dict[str, Any] = {}
    for key in properties:
        if key in payload:
            mapped[key] = payload[key]
            continue
        for source_key, aliases in ALIASES.items():
            if key in aliases and source_key in payload:
                mapped[key] = payload[source_key]
                break
    if "contract" in properties:
        mapped["contract"] = payload
    if "data_product" in properties:
        mapped["data_product"] = payload
    return mapped


def publish_contract(
    contract_path: Path,
    environment: str,
    config_path: Path,
    tool_name: str | None = None,
    dry_run: bool = False,
    offline: bool = False,
) -> dict[str, Any]:
    review = review_contract_path(contract_path)
    payload = build_publish_payload(contract_path, environment)
    if dry_run:
        return {
            "mode": "dry_run",
            "payload": payload,
            "publishable": review.readiness == "ready",
            "review": review.to_dict(),
        }
    if review.readiness != "ready":
        raise ValueError("Contract is not publishable. Run review-data-product first and resolve gaps.")

    command = ["offline-demo"]
    if offline:
        client: StdioMcpClient | OfflineMcpClient = OfflineMcpClient()
    else:
        command, env = load_mcp_server_config(config_path)
        client = StdioMcpClient(command, env=env)
    try:
        tools = initialize_and_list_tools(client)
        tool = select_publish_tool(tools, explicit_name=tool_name)
        mapped_payload = map_payload_to_tool(tool, payload)
        result = client.request(
            "tools/call",
            {"name": tool["name"], "arguments": mapped_payload},
        )
    finally:
        client.close()

    return {
        "mode": "offline_demo" if offline else "stdio",
        "tool": tool["name"],
        "request_payload": payload,
        "mapped_arguments": mapped_payload,
        "result": result,
    }


def render_publish_result(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True)
