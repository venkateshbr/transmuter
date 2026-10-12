#!/usr/bin/env python3
"""Regression checks for repository CI and release configuration."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_yaml(relative_path: str) -> dict[str, object]:
    with (ROOT / relative_path).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def require(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def main() -> int:
    errors: list[str] = []

    workflows = [
        ".github/workflows/ci.yml",
        ".github/workflows/release.yml",
        ".github/workflows/supply-chain-watch.yml",
    ]
    for path in workflows:
        load_yaml(path)

    release_text = (ROOT / workflows[1]).read_text(encoding="utf-8")
    require(
        "packages: write" in release_text,
        "release workflow must grant packages: write",
        errors,
    )
    require(
        "apps/api/Dockerfile.prod" in release_text,
        "release must use API production Dockerfile",
        errors,
    )
    require(
        "apps/web/Dockerfile" in release_text, "release must use web Dockerfile", errors
    )
    require(
        "context: ." in release_text,
        "API image must build from repository root",
        errors,
    )
    require(
        "context: ./apps/web" in release_text,
        "web image must build from apps/web",
        errors,
    )
    require(
        "./backend" not in release_text and "./frontend" not in release_text,
        "generic image paths remain",
        errors,
    )
    require(
        "HOSTINGER_HOST" not in release_text,
        "release references unavailable SSH secrets",
        errors,
    )
    require(
        "HOSTINGER_USER" not in release_text,
        "release references unavailable SSH secrets",
        errors,
    )
    require(
        "HOSTINGER_SSH_KEY" not in release_text,
        "release references unavailable SSH secrets",
        errors,
    )
    require(
        "backend/pyproject.toml" not in release_text,
        "release references nonexistent backend metadata",
        errors,
    )
    require(
        "apps/api/pyproject.toml" in release_text,
        "release must read version from API metadata",
        errors,
    )

    supply_text = (ROOT / workflows[2]).read_text(encoding="utf-8")
    require(
        "working-directory: apps/web" in supply_text,
        "supply-chain scan must target apps/web",
        errors,
    )
    require(
        "npm audit --audit-level=high" in supply_text,
        "supply-chain audit must block high findings",
        errors,
    )
    require(
        "npm audit --audit-level=high 2>/dev/null || true" not in supply_text,
        "npm audit still fails open",
        errors,
    )

    ci_text = (ROOT / workflows[0]).read_text(encoding="utf-8")
    require("Commitlint" in ci_text, "CI does not run commitlint", errors)
    require("agentshield scan" in ci_text, "CI does not run AgentShield", errors)
    require(
        "agentshield scan --path ../../agents" in ci_text,
        "AgentShield must scan the repository agent configuration",
        errors,
    )
    require(
        "agentshield scan --path ../../.github" not in ci_text,
        "AgentShield cannot meaningfully scan GitHub workflow files",
        errors,
    )
    require(
        "npm ci --ignore-scripts --legacy-peer-deps" in ci_text,
        "governance tooling install is not deterministic",
        errors,
    )

    dependabot = load_yaml(".github/dependabot.yml")
    npm_updates = [
        update
        for update in dependabot.get("updates", [])  # type: ignore[union-attr]
        if update.get("package-ecosystem") == "npm"
    ]
    require(len(npm_updates) == 1, "expected one npm Dependabot configuration", errors)
    if npm_updates:
        npm_update = npm_updates[0]
        require(
            npm_update.get("open-pull-requests-limit", 99) <= 5,
            "npm Dependabot PR limit is noisy",
            errors,
        )
        ignores = npm_update.get("ignore", [])
        angular_ignores = [
            item
            for item in ignores
            if item.get("dependency-name") in {"@angular/*", "@angular-devkit/*"}
        ]
        require(
            len(angular_ignores) == 2, "Angular major upgrades are not ignored", errors
        )
        require(
            all(
                "version-update:semver-major" in item.get("update-types", [])
                for item in angular_ignores
            ),
            "Angular ignore rules must target semver-major updates",
            errors,
        )

    codeowners = (ROOT / ".github/CODEOWNERS").read_text(encoding="utf-8")
    owners = set(re.findall(r"(?<!#)@[A-Za-z0-9_-]+", codeowners))
    require(
        owners == {"@venkateshbr"},
        f"CODEOWNERS has unenforceable owners: {sorted(owners)}",
        errors,
    )

    package = json.loads((ROOT / "apps/web/package.json").read_text(encoding="utf-8"))
    dev_dependencies = package.get("devDependencies", {})
    require(
        dev_dependencies.get("@commitlint/cli") == "21.2.2",
        "commitlint CLI must be exact-pinned",
        errors,
    )
    require(
        dev_dependencies.get("@commitlint/config-conventional") == "21.2.2",
        "commitlint config must be exact-pinned",
        errors,
    )
    require(
        dev_dependencies.get("ecc-agentshield") == "1.4.0",
        "AgentShield must be exact-pinned",
        errors,
    )

    if errors:
        print("CI configuration regression failures:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Validated {len(workflows)} workflows and repository CI policy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
