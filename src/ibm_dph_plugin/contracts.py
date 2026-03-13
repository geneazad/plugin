from __future__ import annotations

import json
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = ROOT / "contracts"
METRICS_DIR = ROOT / "metrics"
SCHEMA_PATH = ROOT / "schemas" / "contract.schema.json"
TEMPLATE_PATH = ROOT / "templates" / "metric_contract.yaml"


@dataclass
class ReviewResult:
    contract_path: Path
    sql_path: Path | None
    strengths: list[str]
    gaps: list[str]
    fixes: list[str]
    readiness: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_path": str(self.contract_path),
            "sql_path": str(self.sql_path) if self.sql_path else None,
            "strengths": self.strengths,
            "gaps": self.gaps,
            "fixes": self.fixes,
            "readiness": self.readiness,
        }


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML object")
    return data


def save_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)


def load_schema() -> dict[str, Any]:
    with SCHEMA_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_contract(contract: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(load_schema())
    errors = []
    for error in validator.iter_errors(contract):
        location = ".".join(str(part) for part in error.path) or "<root>"
        errors.append(f"{location}: {error.message}")
    return sorted(errors)


def contract_paths() -> list[Path]:
    return sorted(CONTRACTS_DIR.glob("*.yaml"))


def load_contracts() -> list[tuple[Path, dict[str, Any]]]:
    return [(path, load_yaml(path)) for path in contract_paths()]


def sql_path_for_contract(contract: dict[str, Any]) -> Path:
    name = contract["name"]
    return METRICS_DIR / f"{name}.sql"


def normalize_identifier(value: str) -> str:
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def find_duplicates(candidate_name: str, candidate_description: str) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    for path, contract in load_contracts():
        name_score = similarity(candidate_name, contract.get("name", ""))
        description_score = similarity(candidate_description, contract.get("description", ""))
        score = max(name_score, description_score)
        if score >= 0.72:
            matches.append(
                {
                    "path": str(path),
                    "name": contract.get("name"),
                    "score": round(score, 3),
                }
            )
    return sorted(matches, key=lambda item: item["score"], reverse=True)


def load_template() -> dict[str, Any]:
    return load_yaml(TEMPLATE_PATH)
