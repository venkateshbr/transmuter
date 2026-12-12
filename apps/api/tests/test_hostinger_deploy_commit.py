"""Deployed-commit verification for the Hostinger deploy scripts.

The shell scripts run for real against a stub ``curl`` placed first on PATH, so
no request leaves the machine. These are developer checks, not acceptance.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

ROOT = Path(__file__).resolve().parents[3]
HOSTINGER = ROOT / "infra" / "hostinger"
OTHER_SHA = "1" * 40

STUB_CURL = """#!/bin/sh
# Test stub: never performs a network request.
post=""
prev=""
for arg in "$@"; do
  [ "$arg" = "POST" ] && post=1
  [ "$prev" = "-d" ] && printf '%s' "$arg" > "$FAKE_CURL_BODY"
  prev="$arg"
done
if [ -n "$post" ]; then
  printf '{}\\n200'
  exit 0
fi
case "$*" in
  */docker/*) printf '%s' "$FAKE_PROJECT_JSON" ;;
  *) printf '%s' "$FAKE_HEALTH_JSON" ;;
esac
"""


def _stub_env(tmp_path: Path, health_commit: str | None) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    curl = bin_dir / "curl"
    curl.write_text(STUB_CURL, encoding="utf-8")
    curl.chmod(0o755)
    health: dict[str, object] = {"status": "ok", "version": "0.1.0"}
    if health_commit is not None:
        health["commit"] = health_commit
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("HOSTINGER_", "TRANSMUTER_", "OFFLINE_"))
    }
    env.update(
        PATH=f"{bin_dir}{os.pathsep}{env['PATH']}",
        FAKE_HEALTH_JSON=json.dumps(health),
        FAKE_PROJECT_JSON=json.dumps({"environment": ""}),
        FAKE_CURL_BODY=str(tmp_path / "curl-body.json"),
        COMMIT_CHECK_ATTEMPTS="1",
        COMMIT_CHECK_DELAY="0",
    )
    for name in ("EXPECTED_COMMIT", "CONFIRM_PROMOTE", "ENV_FILE", "DEV_PUBLIC_BASE_URL"):
        env.pop(name, None)
    return env


def _scratch_repo(tmp_path: Path) -> tuple[Path, str]:
    """A throwaway clean git repo holding a copy of the deploy scripts."""
    repo = tmp_path / "repo"
    shutil.copytree(
        HOSTINGER,
        repo / "infra" / "hostinger",
        ignore=shutil.ignore_patterns("__pycache__", ".env", ".env.dev"),
    )
    git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.test"]
    subprocess.run([*git, "init", "-q"], cwd=repo, check=True)
    subprocess.run([*git, "add", "-A"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "--no-verify", "-m", "scratch"], cwd=repo, check=True)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    return repo, sha


def _replace_with_marker(repo: Path, script: str, marker: Path) -> None:
    """Swap a script for a marker writer and commit, keeping the tree clean."""
    path = repo / "infra" / "hostinger" / script
    path.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
    git = ["git", "-c", "user.name=test", "-c", "user.email=test@example.test"]
    subprocess.run([*git, "commit", "-q", "--no-verify", "-am", "marker"], cwd=repo, check=True)


def test_health_reports_the_build_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(app)
    assert client.get("/health").json()["commit"] == settings.transmuter_build_commit

    monkeypatch.setattr(settings, "transmuter_build_commit", OTHER_SHA)
    assert client.get("/health").json()["commit"] == OTHER_SHA


def test_commit_is_baked_at_build_time_not_injected_at_runtime() -> None:
    dockerfile = (ROOT / "apps/api/Dockerfile.prod").read_text(encoding="utf-8")
    compose = (ROOT / "docker-compose.hostinger.yml").read_text(encoding="utf-8")
    builder = (HOSTINGER / "build-candidate-via-api.py").read_text(encoding="utf-8")

    assert "ARG TRANSMUTER_GIT_SHA=unknown" in dockerfile
    assert "ENV TRANSMUTER_BUILD_COMMIT=${TRANSMUTER_GIT_SHA}" in dockerfile
    assert compose.count("TRANSMUTER_GIT_SHA: ${TRANSMUTER_GIT_SHA:-unknown}") == 2
    # A runtime environment entry would let a stale image report the new commit.
    assert "TRANSMUTER_BUILD_COMMIT" not in compose
    assert "--build-arg TRANSMUTER_GIT_SHA={commit}" in builder


@pytest.mark.parametrize("script", ["validate-dev.sh", "validate-prod.sh"])
def test_validator_passes_only_when_expected_commit_is_live(tmp_path: Path, script: str) -> None:
    env = _stub_env(tmp_path, OTHER_SHA)

    matching = subprocess.run(
        [str(HOSTINGER / script)],
        env={**env, "EXPECTED_COMMIT": OTHER_SHA},
        capture_output=True,
        text=True,
    )
    assert matching.returncode == 0, matching.stderr
    assert f"is running {OTHER_SHA}" in matching.stdout

    stale = subprocess.run(
        [str(HOSTINGER / script)],
        env={**env, "EXPECTED_COMMIT": "2" * 40},
        capture_output=True,
        text=True,
    )
    assert stale.returncode == 1
    assert "Deployed commit check failed" in stale.stderr
    assert f"reported: {OTHER_SHA}" in stale.stderr
    assert "validation passed" not in stale.stdout


def test_validator_fails_when_running_image_reports_no_commit(tmp_path: Path) -> None:
    result = subprocess.run(
        [str(HOSTINGER / "validate-dev.sh")],
        env={**_stub_env(tmp_path, None), "EXPECTED_COMMIT": OTHER_SHA},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "reported: <none>" in result.stderr


def test_deploy_sends_the_commit_as_the_only_git_sha_entry(tmp_path: Path) -> None:
    repo, sha = _scratch_repo(tmp_path)
    env = _stub_env(tmp_path, None)
    env.update(
        HOSTINGER_API_TOKEN="test-token-not-a-secret",
        SKIP_GIT_REMOTE_CHECK="1",
        FAKE_PROJECT_JSON=json.dumps(
            {"environment": f"APP_NAME=Kept\nTRANSMUTER_GIT_SHA={OTHER_SHA}\n"}
        ),
    )

    result = subprocess.run(
        [str(repo / "infra/hostinger/deploy-dev.sh")],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    body = json.loads((tmp_path / "curl-body.json").read_text(encoding="utf-8"))
    lines = body["environment"].splitlines()
    assert "APP_NAME=Kept" in lines
    assert [line for line in lines if line.startswith("TRANSMUTER_GIT_SHA=")] == [
        f"TRANSMUTER_GIT_SHA={sha}"
    ]


@pytest.mark.parametrize("dev_commit", [OTHER_SHA, None, "unknown"])
def test_promote_refuses_a_commit_dev_is_not_running(
    tmp_path: Path, dev_commit: str | None
) -> None:
    repo, _ = _scratch_repo(tmp_path)
    marker = tmp_path / "prod-deploy-ran"
    _replace_with_marker(repo, "deploy-prod.sh", marker)

    result = subprocess.run(
        [str(repo / "infra/hostinger/promote-dev-to-prod.sh")],
        cwd=repo,
        env={**_stub_env(tmp_path, dev_commit), "CONFIRM_PROMOTE": "1"},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "Refusing to promote" in result.stderr
    assert not marker.exists()


def test_promote_proceeds_when_checkout_is_the_commit_on_dev(tmp_path: Path) -> None:
    repo, _ = _scratch_repo(tmp_path)
    marker = tmp_path / "prod-deploy-ran"
    _replace_with_marker(repo, "deploy-prod.sh", marker)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

    result = subprocess.run(
        [str(repo / "infra/hostinger/promote-dev-to-prod.sh")],
        cwd=repo,
        env={**_stub_env(tmp_path, sha), "CONFIRM_PROMOTE": "1"},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert marker.exists()
    assert f"is running {sha}" in result.stdout
    assert "Production promotion command completed." in result.stdout
