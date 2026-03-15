from __future__ import annotations

import argparse
import json
from pathlib import Path

from .create_product import create_data_product
from .env_config import apply_env_file
from .github_automation import build_pr_preview, create_branch_commit_and_push, create_or_update_pr, generate_pr_body
from .mcp_client import diagnose_mcp_server
from .publish_product import publish_contract, render_publish_result
from .review_product import review_contract_path, review_many


ROOT = Path(__file__).resolve().parents[2]


def _json_dump(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dph-plugin")
    parser.add_argument("--env-file", default=str(ROOT / ".env.local"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create-data-product")
    create.add_argument("--request", required=True, help="Business request for the new data product.")
    create.add_argument("--force", action="store_true", help="Create even if a near-duplicate exists.")

    review = subparsers.add_parser("review-data-product")
    review.add_argument("contracts", nargs="+", help="Contract files to review.")

    publish = subparsers.add_parser("publish-data-product")
    publish.add_argument("contract", help="Contract file to publish.")
    publish.add_argument("--environment", required=True, help="Target DPH environment.")
    publish.add_argument("--mcp-config", default=str(ROOT / ".mcp.json"))
    publish.add_argument("--tool-name")
    publish.add_argument("--dry-run", action="store_true")
    publish.add_argument("--offline", action="store_true")

    diagnose = subparsers.add_parser("mcp-diagnose")
    diagnose.add_argument("--mcp-config", default=str(ROOT / ".mcp.json"))
    diagnose.add_argument("--timeout", type=float, default=10.0)
    diagnose.add_argument("--offline", action="store_true")

    pr_body = subparsers.add_parser("generate-pr-body")
    pr_body.add_argument("contract", help="Contract file used to generate the body.")
    pr_body.add_argument("--review-json", help="Optional review summary JSON file.")

    create_pr = subparsers.add_parser("create-pr")
    create_pr.add_argument("--branch", required=True)
    create_pr.add_argument("--commit-message", required=True)
    create_pr.add_argument("--title", required=True)
    create_pr.add_argument("--body-file", required=True)
    create_pr.add_argument("--base", default="main")
    create_pr.add_argument("--contract", required=True)
    create_pr.add_argument("--paths", nargs="*", default=[])
    create_pr.add_argument("--offline", action="store_true")

    update_pr = subparsers.add_parser("update-pr")
    update_pr.add_argument("--number", required=True, type=int)
    update_pr.add_argument("--title", required=True)
    update_pr.add_argument("--body-file", required=True)
    update_pr.add_argument("--branch", default="")
    update_pr.add_argument("--base", default="main")
    update_pr.add_argument("--offline", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    env_file = Path(args.env_file) if getattr(args, "env_file", None) else None
    apply_env_file(env_file)

    if args.command == "create-data-product":
        _json_dump(create_data_product(args.request, force=args.force))
        return 0

    if args.command == "review-data-product":
        payload = review_many([Path(item) for item in args.contracts])
        _json_dump(payload)
        return 0 if payload["readiness"] == "ready" else 1

    if args.command == "publish-data-product":
        payload = publish_contract(
            Path(args.contract),
            environment=args.environment,
            config_path=Path(args.mcp_config),
            tool_name=args.tool_name,
            dry_run=args.dry_run,
            offline=args.offline,
        )
        print(render_publish_result(payload))
        return 0

    if args.command == "mcp-diagnose":
        payload = diagnose_mcp_server(
            config_path=Path(args.mcp_config),
            timeout_seconds=args.timeout,
            offline=args.offline,
        )
        _json_dump(payload)
        return 0

    if args.command == "generate-pr-body":
        review_json = None
        if args.review_json:
            review_json = json.loads(Path(args.review_json).read_text(encoding="utf-8"))
        print(generate_pr_body(Path(args.contract), review_json))
        return 0

    if args.command == "create-pr":
        body = Path(args.body_file).read_text(encoding="utf-8")
        if args.offline:
            payload = build_pr_preview(
                branch=args.branch,
                base=args.base,
                title=args.title,
                body=body,
            )
        else:
            create_branch_commit_and_push(
                branch=args.branch,
                commit_message=args.commit_message,
                paths=[Path(item) for item in args.paths] if args.paths else None,
            )
            payload = create_or_update_pr(
                branch=args.branch,
                base=args.base,
                title=args.title,
                body=body,
            )
        _json_dump(payload)
        return 0

    if args.command == "update-pr":
        body = Path(args.body_file).read_text(encoding="utf-8")
        if args.offline:
            payload = build_pr_preview(
                branch=args.branch or f"pr-{args.number}",
                base=args.base,
                title=args.title,
                body=body,
            )
            payload["number"] = args.number
        else:
            payload = create_or_update_pr(
                branch=args.branch,
                base=args.base,
                title=args.title,
                body=body,
                existing_pr=args.number,
            )
        _json_dump(payload)
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2
