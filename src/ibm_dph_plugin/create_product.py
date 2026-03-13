from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .contracts import (
    CONTRACTS_DIR,
    METRICS_DIR,
    find_duplicates,
    load_template,
    normalize_identifier,
    save_yaml,
    sql_path_for_contract,
)


POLICY_MAP = {
    "internal-only": "internal_only",
    "internal only": "internal_only",
    "restricted": "restricted",
    "public": "public",
}


def infer_name(request: str) -> str:
    patterns = [
        r"called\s+([a-zA-Z][a-zA-Z0-9_\-]+)",
        r"named\s+([a-zA-Z][a-zA-Z0-9_\-]+)",
        r"data product\s+([a-zA-Z][a-zA-Z0-9_\-]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, request, flags=re.IGNORECASE)
        if match:
            return normalize_identifier(match.group(1))
    raise ValueError("Could not infer a data product name from the request.")


def infer_owner(request: str) -> str:
    match = re.search(r"owner\s+is\s+([a-zA-Z0-9 _-]+)", request, flags=re.IGNORECASE)
    if match:
        return normalize_identifier(match.group(1).strip().rstrip("."))
    return "data_product_team"


def infer_policy(request: str) -> str:
    lowered = request.lower()
    for label, policy in POLICY_MAP.items():
        if label in lowered:
            return policy
    return "internal_only"


def infer_description(request: str, name: str) -> str:
    match = re.search(r"that\s+(.+?)(?:\.|$)", request, flags=re.IGNORECASE)
    if match:
        text = match.group(1).strip()
        return text[0].upper() + text[1:]
    return f"Governed metric for {name.replace('_', ' ')}."


def infer_domain(owner: str, request: str) -> str:
    tokens = f"{owner} {request}".lower()
    if "finance" in tokens or "invoice" in tokens:
        return "finance"
    if "sales" in tokens:
        return "sales"
    if "marketing" in tokens:
        return "marketing"
    return "general"


def infer_metric_type(request: str) -> str:
    if "score" in request.lower():
        return "score"
    return "aggregate"


def generate_sql(name: str, request: str) -> str:
    due_match = re.search(r"unpaid invoices due in the next (\d+) days", request, flags=re.IGNORECASE)
    if due_match:
        days = due_match.group(1)
        return (
            f"SELECT SUM(invoice_amount) AS {name}\n"
            "FROM finance.invoices\n"
            "WHERE payment_status != 'paid'\n"
            f"  AND due_date <= CURRENT_DATE + {days};\n"
        )
    return (
        f"-- TODO: replace with the governed SQL definition for {name}\n"
        f"SELECT COUNT(*) AS {name}\n"
        "FROM source_table;\n"
    )


def create_data_product(request: str, force: bool = False) -> dict[str, Any]:
    name = infer_name(request)
    owner = infer_owner(request)
    description = infer_description(request, name)
    duplicates = find_duplicates(name, description)
    if duplicates and not force:
        top = duplicates[0]
        raise ValueError(
            f"Potential duplicate found: {top['name']} at {top['path']} "
            f"(similarity={top['score']}). Re-run with --force to override."
        )

    contract = load_template()
    contract["name"] = name
    contract["description"] = description
    contract["owner"] = owner
    contract["domain"] = infer_domain(owner, request)
    contract["sharing_policy"] = infer_policy(request)
    contract["metric_type"] = infer_metric_type(request)
    contract["semantic_query"] = f"metrics.{name}"
    contract["endpoint"] = f"/metrics/{name}"

    contract_path = CONTRACTS_DIR / f"{name}.yaml"
    sql_path = sql_path_for_contract(contract)
    sql = generate_sql(name, request)

    save_yaml(contract_path, contract)
    sql_path.parent.mkdir(parents=True, exist_ok=True)
    sql_path.write_text(sql, encoding="utf-8")

    return {
        "contract_path": str(contract_path),
        "sql_path": str(sql_path),
        "duplicates": duplicates,
        "contract": contract,
    }
