#!/usr/bin/env python3
"""Deploy this app on Coolify and wait until the deployment of CI_COMMIT_SHA finishes and the app is healthy."""
import json, os, sys, time, urllib.request

E = os.environ
BASE = E["COOLIFY_API_URL"].rstrip("/") + "/api/v1"
APP, SHA, BRANCH = E["COOLIFY_RESOURCE_UUID"], E["CI_COMMIT_SHA"].lower(), E["CI_COMMIT_BRANCH"]
DEADLINE = time.time() + int(E.get("COOLIFY_DEPLOY_TIMEOUT_SECONDS") or 1500)


def call(path, method="GET", data=None):
    req = urllib.request.Request(
        BASE + path, method=method, data=json.dumps(data).encode() if data is not None else None,
        headers={"Authorization": "Bearer " + E["COOLIFY_API_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main():
    app = call(f"/applications/{APP}")
    if app.get("build_pack") != "dockerfile":
        sys.exit("Resource is not a Dockerfile application.")
    if app.get("git_branch") != BRANCH:  # keep Coolify on the branch being released
        call(f"/applications/{APP}", "PATCH", {"git_branch": BRANCH})
    dep = call(f"/deploy?uuid={APP}&force=false", "POST")["deployments"][0]["deployment_uuid"]
    while time.time() < DEADLINE:
        d = call(f"/deployments/{dep}")
        if d["status"] == "finished":
            break
        if d["status"] not in ("queued", "in_progress"):
            sys.exit("Deployment " + d["status"])
        time.sleep(10)
    else:
        sys.exit("Deployment timed out.")
    if d.get("commit", "").lower() != SHA:
        sys.exit("Deployed commit does not match CI_COMMIT_SHA.")
    # The public URL sits behind auth/WAF; rely on the container healthcheck reported by Coolify.
    while time.time() < DEADLINE:
        if call(f"/applications/{APP}")["status"] == "running:healthy":
            return print("Deployed", SHA[:12], "and the app is running:healthy.")
        time.sleep(10)
    sys.exit("App did not become healthy.")


if __name__ == "__main__":
    main()
