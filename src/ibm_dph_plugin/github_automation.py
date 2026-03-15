from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .contracts import load_yaml


def run_git(args: list[str]) -> str:
    completed = subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def ensure_git_repo() -> None:
    try:
        run_git(["rev-parse", "--show-toplevel"])
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Git repository required for PR automation.") from exc


def create_branch_commit_and_push(branch: str, commit_message: str, paths: list[Path] | None = None) -> dict[str, str]:
    ensure_git_repo()
    run_git(["checkout", "-B", branch])
    if paths:
        run_git(["add", *[str(path) for path in paths]])
    else:
        run_git(["add", "-A"])
    try:
        run_git(["commit", "-m", commit_message])
    except subprocess.CalledProcessError as exc:
        if "nothing to commit" not in exc.stderr:
            raise
    run_git(["push", "-u", "origin", branch])
    sha = run_git(["rev-parse", "HEAD"])
    return {"branch": branch, "sha": sha}


def detect_repo_slug() -> str:
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    remote = run_git(["remote", "get-url", "origin"])
    match = re.search(r"github\.com[:/](.+?)(?:\.git)?$", remote)
    if not match:
        raise RuntimeError("Could not infer GitHub repository slug from origin remote.")
    return match.group(1)


def generate_pr_body(contract_path: Path, review_summary: dict[str, Any] | None = None) -> str:
    contract = load_yaml(contract_path)
    lines = [
        "## Summary",
        f"- Data product: `{contract['name']}`",
        f"- Owner: `{contract['owner']}`",
        f"- Domain: `{contract['domain']}`",
        f"- Sharing policy: `{contract['sharing_policy']}`",
        "",
        "## Artifacts",
        f"- Contract: `{contract_path}`",
        f"- SQL: `metrics/{contract['name']}.sql`",
        "",
        "## Publish Impact",
        f"- Endpoint: `{contract['endpoint']}`",
        f"- Delivery method: `{contract['delivery_method']}`",
        "",
        "## Human Approval",
        f"- Required approver role: `{contract['lifecycle']['human_approver_role']}`",
    ]
    if review_summary:
        lines.extend(["", "## Review Findings"])
        for result in review_summary.get("results", []):
            lines.append(f"- Readiness: `{result['readiness']}` for `{result['contract_path']}`")
            for gap in result.get("gaps", [])[:3]:
                lines.append(f"- Gap: {gap}")
    return "\n".join(lines)


def _github_request(method: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required for GitHub API fallback.")
    repo = detect_repo_slug()
    url = f"https://api.github.com/repos/{repo}/{path.lstrip('/')}"
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"GitHub API request failed: {body}") from exc


def create_or_update_pr(
    branch: str,
    base: str,
    title: str,
    body: str,
    existing_pr: int | None = None,
) -> dict[str, Any]:
    if shutil.which("gh"):
        if existing_pr:
            completed = subprocess.run(
                ["gh", "pr", "edit", str(existing_pr), "--title", title, "--body", body],
                check=True,
                capture_output=True,
                text=True,
            )
            return {"mode": "gh", "output": completed.stdout.strip(), "number": existing_pr}
        completed = subprocess.run(
            ["gh", "pr", "create", "--base", base, "--head", branch, "--title", title, "--body", body],
            check=True,
            capture_output=True,
            text=True,
        )
        return {"mode": "gh", "output": completed.stdout.strip()}

    if existing_pr:
        return _github_request("PATCH", f"pulls/{existing_pr}", {"title": title, "body": body})
    return _github_request(
        "POST",
        "pulls",
        {"title": title, "body": body, "head": branch, "base": base},
    )


def build_pr_preview(branch: str, base: str, title: str, body: str) -> dict[str, Any]:
    repo = os.environ.get("GITHUB_REPOSITORY", "<owner>/<repo>")
    return {
        "mode": "offline_preview",
        "repository": repo,
        "base": base,
        "head": branch,
        "title": title,
        "body": body,
        "compare_url": f"https://github.com/{repo}/compare/{base}...{branch}?expand=1",
        "pull_url": f"https://github.com/{repo}/pull/new/{branch}",
    }
