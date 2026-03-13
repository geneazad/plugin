from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .contracts import ReviewResult, load_contracts, load_yaml, sql_path_for_contract, validate_contract


SENSITIVE_PATTERNS = [
    r"\bcustomer_id\b",
    r"\bemail\b",
    r"\bphone\b",
    r"\bssn\b",
    r"\baccount_number\b",
]


def _load_sql(path: Path | None) -> str:
    if path is None or not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def review_contract_path(contract_path: Path) -> ReviewResult:
    contract = load_yaml(contract_path)
    sql_path = sql_path_for_contract(contract)
    sql = _load_sql(sql_path if sql_path.exists() else None)

    strengths: list[str] = []
    gaps: list[str] = []
    fixes: list[str] = []

    errors = validate_contract(contract)
    if errors:
        gaps.extend(errors)
        fixes.append("Bring the contract into compliance with schemas/contract.schema.json.")
    else:
        strengths.append("Contract matches the repo schema.")

    if sql:
        strengths.append("SQL artifact is present.")
        if sql.lstrip().upper().startswith("SELECT"):
            strengths.append("SQL is read-only.")
        else:
            gaps.append("SQL does not begin with a SELECT statement.")
            fixes.append("Replace the SQL with a read-only SELECT query.")
        if "SELECT *" in sql.upper():
            gaps.append("SQL uses SELECT *, which is too broad for a governed metric.")
            fixes.append("Select only the fields needed to compute the metric.")
    else:
        gaps.append("Missing SQL artifact for the contract.")
        fixes.append("Add metrics/<name>.sql for the semantic query.")

    for pattern in SENSITIVE_PATTERNS:
        if re.search(pattern, sql, flags=re.IGNORECASE):
            field = pattern.replace(r"\b", "")
            gaps.append(f"Potential sensitive identifier exposure detected in SQL: {field}.")
            fixes.append("Remove, aggregate, or mask sensitive identifiers before publication.")

    all_contracts = load_contracts()
    current_path = contract_path.resolve()
    same_endpoint = [
        path for path, candidate in all_contracts
        if path.resolve() != current_path and candidate.get("endpoint") == contract.get("endpoint")
    ]
    if same_endpoint:
        gaps.append(f"Endpoint collision with {same_endpoint[0]}.")
        fixes.append("Assign a unique endpoint before approval.")
    else:
        strengths.append("Endpoint is unique across current contracts.")

    if contract.get("lifecycle", {}).get("status") == "approved":
        strengths.append("Lifecycle status allows publication checks.")
    else:
        gaps.append("Lifecycle status is not approved.")
        fixes.append("Obtain human approval and set lifecycle.status to approved before publishing.")

    readiness = "ready" if not gaps else "needs_changes"
    return ReviewResult(
        contract_path=contract_path,
        sql_path=sql_path if sql_path.exists() else None,
        strengths=strengths,
        gaps=gaps,
        fixes=fixes,
        readiness=readiness,
    )


def review_many(paths: list[Path]) -> dict[str, Any]:
    results = [review_contract_path(path) for path in paths]
    readiness = "ready" if all(item.readiness == "ready" for item in results) else "needs_changes"
    return {
        "readiness": readiness,
        "results": [item.to_dict() for item in results],
    }
