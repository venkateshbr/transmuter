#!/usr/bin/env python3
"""Dev-only immutable deployment/provenance through Hostinger API (#505).

Requires PyYAML. Default is a read-only plan; --apply changes dev after saving a
private rollback snapshot. --verify creates only a temporary inspection job.
Docker Manager may recreate Hermes; preserve its image, effective configuration
and named volumes. Never automatically restart old code after an offline migration.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import signal
import subprocess
import time
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "transmuter-dev-hostinger"
spec = importlib.util.spec_from_file_location(
    "hostinger_builder", Path(__file__).with_name("build-candidate-via-api.py")
)
assert spec and spec.loader
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
request = host.request
wait_action = host.wait_action


def checked_commit(commit: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A complete reviewed commit SHA is required")
    subprocess.run(
        ["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT, check=True
    )
    remote = subprocess.check_output(
        ["git", "ls-remote", "origin", "refs/heads/main"], cwd=ROOT, text=True
    ).split()
    if not remote or remote[0] != commit:
        raise ValueError("Candidate must equal pushed origin/main")
    return commit


def env_values(environment: str) -> dict[str, str]:
    result = {}
    for line in environment.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            key = key.strip().removeprefix("export ")
            if key in result:
                raise ValueError(f"Duplicate environment key: {key}")
            result[key] = value.strip().strip("\"'")
    return result


def saved_project() -> dict[str, str]:
    saved = request("GET", f"/docker/{PROJECT}")
    if not isinstance(saved, dict) or not all(
        isinstance(saved.get(k), str) and saved[k] for k in ("content", "environment")
    ):
        raise ValueError("Saved dev content/environment is unavailable")
    env = env_values(saved["environment"])
    expected = {
        "TRANSMUTER_COMPOSE_PROJECT": PROJECT,
        "SUPABASE_SCHEMA": "transmuter_dev",
        "DB_SCHEMA": "transmuter_dev",
        "APP_PUBLIC_URL": "https://transmuter-dev.ishirock.tech",
        "TRANSMUTER_WEB_BIND": "127.0.0.1:4302",
    }
    if any(env.get(k) != v for k, v in expected.items()):
        raise ValueError("Saved environment does not match the fixed dev boundary")
    return {k: saved[k] for k in ("content", "environment")}


def candidate_payload(saved: dict[str, str], commit: str) -> dict[str, str]:
    compose = yaml.safe_load(saved["content"])
    services = compose["services"]
    if not {"api", "web"}.issubset(services):
        raise ValueError("Saved dev compose is missing API/web")
    tags = {
        "TRANSMUTER_API_IMAGE": f"transmuter-api:hostinger-dev-{commit[:12]}",
        "TRANSMUTER_WEB_IMAGE": f"transmuter-web:hostinger-dev-{commit[:12]}",
    }
    for name, variable in (
        ("api", "TRANSMUTER_API_IMAGE"),
        ("worker", "TRANSMUTER_API_IMAGE"),
        ("web", "TRANSMUTER_WEB_IMAGE"),
    ):
        if name in services:
            services[name].pop("build", None)
            services[name]["image"] = "${" + variable + ":?}"
            services[name]["pull_policy"] = "never"
    # safe_load expands YAML merge keys into separate dictionaries. Reuse
    # identical saved mappings so safe_dump emits anchors, preserving values
    # while staying within the Docker API's 8192-byte content limit.
    shared_environment = compose.get("x-api-environment")
    if isinstance(shared_environment, dict):
        for service in services.values():
            if service.get("environment") == shared_environment:
                service["environment"] = shared_environment
    if "hermes" in services:
        # Manager may invoke compose with --build. Keep the existing Hermes
        # image and runtime settings, without rebuilding or pulling its tag.
        services["hermes"].pop("build", None)
        services["hermes"]["pull_policy"] = "never"
    environment = saved["environment"]
    for key, value in tags.items():
        expression = rf"(?m)^(?:export[ \t]+)?{key}[ \t]*=.*$"
        environment = (
            re.sub(expression, f"{key}={value}", environment)
            if re.search(expression, environment)
            else environment.rstrip("\n") + f"\n{key}={value}\n"
        )
    # All other service/environment/volume/network settings remain saved values.
    payload = {
        "project_name": PROJECT,
        "content": yaml.safe_dump(compose, sort_keys=False),
        "environment": environment,
    }
    host.validate_docker_payload(payload)
    return payload


def private_snapshot(saved: dict[str, str], commit: str) -> Path:
    path = (
        ROOT
        / "scratch"
        / f"hostinger-dev-rollback-{commit[:12]}-{uuid.uuid4().hex[:8]}.json"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "check-ignore", "--quiet", str(path)], cwd=ROOT, check=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump(saved, handle)
    return path


def temporary_job(
    content: str, environment: str, prefix: str, marker: str, timeout: int = 360
) -> list[str]:
    host.validate_docker_payload({"content": content, "environment": environment})
    project = f"transmuter-dev-{prefix}-{uuid.uuid4().hex[:10]}"

    def interrupted(signum: int, frame: object) -> None:
        raise KeyboardInterrupt(f"Interrupted by signal {signum}")

    handlers = {
        s: signal.signal(s, interrupted) for s in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        submission = request(
            "POST",
            "/docker",
            {
                "project_name": project,
                "content": content,
                "environment": environment or "TRANSMUTER_ACCEPTANCE_JOB=1\n",
            },
        )
        wait_action(submission)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                logs = request("GET", f"/docker/{project}/logs")
            except RuntimeError:
                time.sleep(5)
                continue
            lines = (
                [
                    line
                    for service in logs
                    if isinstance(service, dict)
                    for entry in service.get("entries", [])
                    for line in str(entry.get("line", "")).splitlines()
                ]
                if isinstance(logs, list)
                else []
            )
            if marker in [line.strip() for line in lines]:
                return lines
            time.sleep(5)
        raise RuntimeError(f"Temporary {prefix} job did not prove completion")
    finally:
        for s in handlers:
            signal.signal(s, signal.SIG_IGN)
        try:
            for attempt in range(3):
                try:
                    wait_action(request("DELETE", f"/docker/{project}/down"))
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise RuntimeError(
                            f"Cleanup failed: remove {project} immediately"
                        ) from exc
                    time.sleep(2)
        finally:
            for s, handler in handlers.items():
                signal.signal(s, handler)


def inspect_runtime(commit: str, attempts: int = 1) -> dict[str, list[str]]:
    marker = "TRANSMUTER_INSPECTION_COMPLETE"
    script = f"""set -eu
for attempt in $(seq 1 {attempts}); do
  echo INSPECTION_ROUND_BEGIN
  api_observed=''; web_observed=''; worker_observed=''; api_count=0; web_count=0; extra_ready=yes
  for service in api web worker hermes; do
    ids=$(docker ps -aq --filter label=com.docker.compose.project={PROJECT} --filter label=com.docker.compose.service=$service)
    for id in $ids; do
      image=$(docker inspect --format '{{{{.Image}}}}' "$id")
      revision=$(docker image inspect --format '{{{{with index .Config "Labels"}}}}{{{{with index . "org.opencontainers.image.revision"}}}}{{{{.}}}}{{{{end}}}}{{{{end}}}}' "$image")
      identity=$(docker inspect --format '{{{{.Id}}}}|{{{{.Config.Image}}}}|{{{{.Image}}}}' "$id")
      state=$(docker inspect --format '{{{{.State.Running}}}}|{{{{with index .State "Health"}}}}{{{{.Status}}}}{{{{else}}}}none{{{{end}}}}' "$id")
      tag=${{identity#*|}}; tag=${{tag%%|*}}
      case "$service" in
        api) api_observed="$image|$revision|$state|$tag"; api_count=$((api_count + 1)) ;;
        web) web_observed="$image|$revision|$state|$tag"; web_count=$((web_count + 1)) ;;
        worker) case "$state" in true\\|*) worker_observed="$image|$revision" ;; esac ;;
        hermes) if [ "$state" != 'true|healthy' ]; then extra_ready=no; fi ;;
      esac
      if [ "$service" = hermes ]; then
        env_values=$(docker inspect --format '{{{{range (index .Config "Env")}}}}{{{{println .}}}}{{{{end}}}}' "$id")
        env_hash=$(printf '%s\\n' "$env_values" | LC_ALL=C sort | sha256sum | cut -d ' ' -f1)
        config_values=$(docker inspect --format '{{{{json (index .Config "Cmd")}}}}|{{{{json (index .Config "Entrypoint")}}}}|{{{{json (index .Config "User")}}}}|{{{{json (index .Config "WorkingDir")}}}}|{{{{json (index .Config "ExposedPorts")}}}}|{{{{json (index .HostConfig "PortBindings")}}}}|{{{{json (index .HostConfig "RestartPolicy")}}}}|{{{{json (index .HostConfig "Privileged")}}}}|{{{{json (index .HostConfig "ReadonlyRootfs")}}}}|{{{{json (index .HostConfig "CapAdd")}}}}|{{{{json (index .HostConfig "CapDrop")}}}}|{{{{json (index .HostConfig "SecurityOpt")}}}}|{{{{json (index .HostConfig "NetworkMode")}}}}|{{{{json (index .HostConfig "ExtraHosts")}}}}|{{{{json (index .HostConfig "Dns")}}}}|{{{{json (index .HostConfig "PidMode")}}}}|{{{{json (index .HostConfig "IpcMode")}}}}|{{{{json (index .HostConfig "UsernsMode")}}}}' "$id")
        config_hash=$(printf '%s\\n%s\\n' "$env_hash" "$config_values" | sha256sum | cut -d ' ' -f1)
        mount_values=$(docker inspect --format '{{{{json .Mounts}}}}' "$id")
        mount_hash=$(printf '%s\\n' "$mount_values" | sha256sum | cut -d ' ' -f1)
        printf 'RUNTIME|%s|%s|%s|%s|%s|%s\\n' "$service" "$identity" "$revision" "$state" "$config_hash" "$mount_hash"
      else
        printf 'RUNTIME|%s|%s|%s|%s\\n' "$service" "$identity" "$revision" "$state"
      fi
    done
  done
  for kind in api web; do
    candidate=$(docker image inspect --format '{{{{.Id}}}}|{{{{with index .Config "Labels"}}}}{{{{with index . "org.opencontainers.image.revision"}}}}{{{{.}}}}{{{{end}}}}{{{{end}}}}' "transmuter-$kind:hostinger-dev-{commit[:12]}")
    printf 'CANDIDATE|%s|%s\\n' "$kind" "$candidate"
    case "$kind" in api) api_candidate="$candidate" ;; web) web_candidate="$candidate" ;; esac
  done
  echo INSPECTION_ROUND
  case "$api_candidate" in *\\|{commit}) ;; *) extra_ready=no ;; esac
  case "$web_candidate" in *\\|{commit}) ;; *) extra_ready=no ;; esac
  if [ -n "$worker_observed" ] && [ "$worker_observed" != "$api_candidate" ]; then extra_ready=no; fi
  if [ "$api_count" -eq 1 ] && [ "$web_count" -eq 1 ] && [ "$extra_ready" = yes ] && [ "$api_observed" = "$api_candidate|true|healthy|transmuter-api:hostinger-dev-{commit[:12]}" ] && [ "$web_observed" = "$web_candidate|true|healthy|transmuter-web:hostinger-dev-{commit[:12]}" ]; then break; fi
  if [ "$attempt" -lt {attempts} ]; then sleep 5; fi
done
echo {marker}
"""
    content = yaml.safe_dump(
        {
            "services": {
                "inspect": {
                    "image": "docker:27-cli",
                    "restart": "no",
                    "volumes": ["/var/run/docker.sock:/var/run/docker.sock:ro"],
                    "command": ["sh", "-ec", script.replace("$", "$$")],
                }
            }
        },
        sort_keys=False,
    )
    lines = temporary_job(content, "", "inspect", marker, timeout=attempts * 5 + 120)
    result = {}
    for line in lines:
        if line.strip() == "INSPECTION_ROUND_BEGIN":
            result = {}
            continue
        parts = line.strip().split("|")
        if parts[0] in {"RUNTIME", "CANDIDATE"}:
            key = parts[0] + ":" + parts[1]
            if key in result:
                raise RuntimeError(f"Multiple containers/images returned for {key}")
            result[key] = parts[2:]
    return result


def verify_runtime(
    actual: dict[str, list[str]],
    commit: str,
    before: dict[str, list[str]] | None = None,
) -> None:
    for service in ("api", "web"):
        candidate = actual.get("CANDIDATE:" + service, [])
        running = actual.get("RUNTIME:" + service, [])
        if (
            len(candidate) != 2
            or candidate[1] != commit
            or len(running) != 6
            or running[2:5] != [candidate[0], commit, "true"]
            or running[5] != "healthy"
        ):
            raise RuntimeError(
                f"{service} runtime image/revision/health does not match candidate"
            )
        if running[1] != f"transmuter-{service}:hostinger-dev-{commit[:12]}":
            raise RuntimeError(f"{service} runtime uses a different image tag")
    worker = actual.get("RUNTIME:worker")
    if worker and worker[4] == "true" and worker[2:4] != actual["RUNTIME:api"][2:4]:
        raise RuntimeError("Running worker is on a different API image/revision")
    hermes = actual.get("RUNTIME:hermes")
    if hermes and (
        len(hermes) != 8
        or hermes[4:6] != ["true", "healthy"]
        or not all(re.fullmatch(r"[0-9a-f]{64}", value) for value in hermes[6:])
    ):
        raise RuntimeError("Hermes configuration/mount fingerprints are missing")
    if before:
        prior_hermes = before.get("RUNTIME:hermes")
        if bool(prior_hermes) != bool(hermes) or (
            prior_hermes and hermes and prior_hermes[1:] != hermes[1:]
        ):
            raise RuntimeError(
                "Hermes image/configuration/volume/state changed; investigate before acceptance"
            )
    if before and any(
        before.get("CANDIDATE:" + service) != actual.get("CANDIDATE:" + service)
        for service in ("api", "web")
    ):
        raise RuntimeError("Candidate image IDs changed during deployment")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    commit = checked_commit(args.commit)
    saved = saved_project()
    payload = candidate_payload(saved, commit)
    if not (args.apply or args.verify):
        print(
            f"Plan: preserve saved dev environment/Hermes/volumes; deploy immutable API/web {commit}; snapshot privately; verify image IDs, OCI revision and health. No mutation performed."
        )
        return
    before = inspect_runtime(commit)
    if args.apply:
        for kind in ("api", "web"):
            if before.get("CANDIDATE:" + kind, [None, None])[1] != commit:
                raise RuntimeError(
                    "Candidate images must be built and revision-labelled before deploy"
                )
        print(f"Private rollback snapshot: {private_snapshot(saved, commit)}")
        wait_action(request("POST", "/docker", payload))
        actual = inspect_runtime(commit, attempts=60)
        verify_runtime(actual, commit, before)
    else:
        actual = before
        verify_runtime(actual, commit)
    print(json.dumps({"commit": commit, "provenance": actual}, indent=2))


if __name__ == "__main__":
    main()
