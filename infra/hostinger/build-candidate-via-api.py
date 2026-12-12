#!/usr/bin/env python3
"""Build immutable dev images through Hostinger when SSH is unavailable (#505).

The temporary builder receives a short-lived archive URL, never a GitHub token.
It builds only the reviewed commit and is removed after the build completes.
Run with: python3 infra/hostinger/build-candidate-via-api.py <pushed-commit-sha>
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://developers.hostinger.com/api/vps/v1/virtual-machines/1695814"


def hostinger_token() -> str:
    values = dict(os.environ)
    env_path = ROOT / ".env"
    for line in env_path.read_text().splitlines() if env_path.exists() else []:
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            if key.strip() in {"HOSTINGER_API_KEY", "HOSTINGER_API_TOKEN"}:
                values.setdefault(key.strip(), value.strip().strip("\"'"))
    token = values.get("HOSTINGER_API_TOKEN") or values.get("HOSTINGER_API_KEY")
    if not token or not re.fullmatch(r"[A-Za-z0-9._~-]+", token):
        raise RuntimeError("A valid Hostinger API token is required")
    return token


def validate_docker_payload(payload: dict | None) -> None:
    if not isinstance(payload, dict):
        raise TypeError("Hostinger Docker submission requires a payload")
    for field in ("content", "environment"):
        value = payload.get(field)
        if not isinstance(value, str) or len(value.encode()) > 8192:
            raise ValueError(
                f"Hostinger Docker {field} must be a string within 8192 bytes; no request submitted"
            )


def request(method: str, path: str, payload: dict | None = None) -> object:
    if method == "POST" and path == "/docker":
        validate_docker_payload(payload)
    config = (
        f'header = "Authorization: Bearer {hostinger_token()}"\nurl = "{BASE}{path}"\n'
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as body:
        args = ["curl", "-fsS", "--max-time", "30", "--config", "-", "-X", method]
        # Retry transport/API read failures, including curl 56. Mutation
        # responses are ambiguous after disconnects and must never be retried.
        if method == "GET":
            args += [
                "--retry",
                "3",
                "--retry-all-errors",
                "--retry-delay",
                "2",
                "--retry-max-time",
                "90",
            ]
        if payload is not None:
            json.dump(payload, body)
            body.flush()
            args += [
                "-H",
                "Content-Type: application/json",
                "--data-binary",
                f"@{body.name}",
            ]
        try:
            result = subprocess.run(
                args,
                input=config,
                text=True,
                capture_output=True,
                check=False,
                timeout=125 if method == "GET" else 35,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"Hostinger {method} {path} exceeded its request time bound"
            ) from None
    if result.returncode:
        raise RuntimeError(
            f"Hostinger {method} {path} failed (curl {result.returncode})"
        )
    return json.loads(result.stdout) if result.stdout.strip() else None


def wait_action(response: object, timeout: int = 300) -> None:
    """Wait for a submitted Hostinger action; never resubmit its mutation."""
    if not isinstance(response, dict):
        raise TypeError("Hostinger mutation did not return an action")
    action = response.get("data", response)
    action_id = action.get("id") if isinstance(action, dict) else None
    if not str(action_id).isdigit():
        raise RuntimeError("Hostinger mutation did not return a valid action ID")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = request("GET", f"/actions/{action_id}")
        if isinstance(status, dict):
            status = status.get("data", status)
        state = status.get("state") if isinstance(status, dict) else None
        if state == "success":
            return
        if state in {"error", "failed"}:
            raise RuntimeError(f"Hostinger action {action_id} failed")
        time.sleep(5)
    raise RuntimeError(f"Hostinger action {action_id} timed out")


def archive_url(commit: str) -> str:
    token = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    config = f'header = "Authorization: Bearer {token}"\nurl = "https://api.github.com/repos/venkateshbr/transmuter/tarball/{commit}"\n'
    result = subprocess.run(
        ["curl", "-fsSI", "--max-time", "30", "--config", "-"],
        input=config,
        text=True,
        capture_output=True,
        check=True,
    )
    location = next(
        (
            line.split(":", 1)[1].strip()
            for line in result.stdout.splitlines()
            if line.lower().startswith("location:")
        ),
        "",
    )
    parsed = urlsplit(location)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "codeload.github.com"
        or not parsed.path.startswith("/venkateshbr/transmuter/")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in {None, 443}
        or any(ord(char) < 32 or char in '"$`\\' for char in location)
    ):
        raise RuntimeError("GitHub did not return the expected short-lived archive URL")
    return location


def main() -> None:
    commit = sys.argv[1] if len(sys.argv) == 2 else ""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit("Pass the complete SHA of the reviewed, pushed commit")
    subprocess.run(
        ["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT, check=True
    )
    project = f"transmuter-dev-build-{commit[:12]}"
    marker = f"BASELINE_BUILD_READY:{commit}"
    content = f"""services:
  builder:
    image: docker:27-cli
    restart: 'no'
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    environment:
      SOURCE_URL: ${{SOURCE_URL:?}}
    command:
      - sh
      - -ec
      - |
        apk add --no-cache curl
        mkdir /tmp/source
        curl -fsSL --retry 2 "$$SOURCE_URL" | tar -xz --strip-components=1 -C /tmp/source
        cd /tmp/source
        docker build --build-arg TRANSMUTER_GIT_SHA={commit} --label org.opencontainers.image.revision={commit} -t transmuter-api:hostinger-dev-{commit[:12]} -f apps/api/Dockerfile.prod .
        docker build --label org.opencontainers.image.revision={commit} -t transmuter-web:hostinger-dev-{commit[:12]} -f apps/web/Dockerfile apps/web
        echo {marker}
"""

    def interrupted(signum: int, frame: object) -> None:
        raise KeyboardInterrupt(f"Build interrupted by signal {signum}")

    previous_handlers = {
        signum: signal.signal(signum, interrupted)
        for signum in (signal.SIGINT, signal.SIGTERM)
    }
    # Even a failed POST can have created the project remotely. Always attempt
    # cleanup after submission; never retain a live Docker-socket builder.
    try:
        submission = request(
            "POST",
            "/docker",
            {
                "project_name": project,
                "content": content,
                "environment": f"SOURCE_URL={archive_url(commit)}\n",
            },
        )
        wait_action(submission)
        print(f"Hostinger accepted builder for reviewed commit {commit}", flush=True)
        deadline = time.monotonic() + 1800
        while time.monotonic() < deadline:
            logs = request("GET", f"/docker/{project}/logs")
            lines = (
                [
                    str(entry.get("line", ""))
                    for service in logs
                    if isinstance(service, dict)
                    for entry in service.get("entries", [])
                ]
                if isinstance(logs, list)
                else []
            )
            if any(line.strip() == marker for line in lines):
                print(
                    f"Verified build completion. API/web tags: hostinger-dev-{commit[:12]}",
                    flush=True,
                )
                return
            time.sleep(5)
        raise RuntimeError(f"Build has not completed before deadline: {project}")
    finally:
        for signum in previous_handlers:
            signal.signal(signum, signal.SIG_IGN)
        try:
            for attempt in range(3):
                try:
                    wait_action(request("DELETE", f"/docker/{project}/down"))
                    print(f"Temporary builder project removed: {project}", flush=True)
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise RuntimeError(
                            f"Temporary builder cleanup failed; remove {project} immediately"
                        ) from exc
                    time.sleep(2)
        finally:
            for signum, previous in previous_handlers.items():
                signal.signal(signum, previous)


if __name__ == "__main__":
    main()
