#!/usr/bin/env python3
"""Avoid building the same engine twice.

Every run of build_engine.yml starts with a `check` job that calls
`engine_dedup.py decide`. It looks at the other active runs for the same engine
(same run name, i.e. same cpu + engine hash) and picks one of:

  build      nobody is building this engine and it is not available: build it.
  join       another run is building it: don't build, wait for it
             (`engine_dedup.py wait <run>`), then run our own callback.
  ready      the engine artifact already exists: don't build, run the callback now.
  duplicate  another active run has the very same callback (same package):
             do nothing, that run will call it.

The callback of a run is identified by the name of its `check` job, which the
workflow sets to the callback inputs.

Environment: GH_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_OUTPUT,
ENGINE_TAG (engine-<cpu>-<hash>), WORKFLOW_FILE (build_engine.yml).
"""
import json
import os
import subprocess
import sys
import time

ACTIVE_STATUSES = ("queued", "in_progress", "waiting", "requested", "pending")
POLL_SECONDS = 60


def classify(jobs):
    """Role of a run, from its (latest attempt's) jobs."""
    check = next((j for j in jobs if j["name"].startswith("check")), None)
    build = next((j for j in jobs if j["name"] == "build"), None)
    if check is None or check["status"] != "completed":
        return "undecided"
    if check["conclusion"] != "success":
        return "failed"
    if build is None:
        return "undecided"
    if build["conclusion"] == "skipped":
        return "joiner"
    if build["status"] == "completed" and build["conclusion"] != "success":
        return "failed"
    return "builder"


def check_key(jobs):
    check = next((j for j in jobs if j["name"].startswith("check")), None)
    return check["name"] if check else None


def decide(me_id, my_key, artifact_ready, peers):
    """Pure decision. peers: [{"id", "role", "key"}] of the OTHER active runs for this engine.

    Returns (action, run_id) with action in build / join / ready / duplicate / wait.
    """
    for p in sorted(peers, key=lambda p: p["id"]):
        if p["key"] != my_key or p["role"] == "failed":
            continue
        # A run that already decided will call this callback; so will an older
        # run that is still deciding (it sees us as the newer duplicate).
        if p["role"] in ("builder", "joiner") or p["id"] < me_id:
            return "duplicate", p["id"]
    if artifact_ready:
        return "ready", None
    builders = sorted(p["id"] for p in peers if p["role"] == "builder")
    if builders:
        return "join", builders[0]
    if any(p["role"] == "undecided" and p["id"] < me_id for p in peers):
        return "wait", None  # an older run is deciding right now; let it go first
    return "build", None


def gh(path):
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def run_jobs(repo, run_id):
    return gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]


def artifact_ready(repo, tag):
    arts = gh(f"repos/{repo}/actions/artifacts?name={tag}&per_page=100")["artifacts"]
    return any(not a["expired"] for a in arts)


def active_peers(repo, workflow, title, me_id):
    seen, peers = set(), []
    for status in ACTIVE_STATUSES:
        runs = gh(f"repos/{repo}/actions/workflows/{workflow}/runs?status={status}&per_page=100")
        for r in runs["workflow_runs"]:
            if r["id"] == me_id or r["id"] in seen or r["display_title"] != title:
                continue
            seen.add(r["id"])
            jobs = run_jobs(repo, r["id"])
            peers.append({"id": r["id"], "role": classify(jobs), "key": check_key(jobs)})
    return peers


def output(**kv):
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        for k, v in kv.items():
            f.write(f"{k}={v}\n")


def cmd_decide():
    repo, tag = os.environ["GITHUB_REPOSITORY"], os.environ["ENGINE_TAG"]
    me_id = int(os.environ["GITHUB_RUN_ID"])
    my_key = check_key(run_jobs(repo, me_id))
    title = f"Build {tag}"
    for _ in range(30):
        peers = active_peers(repo, os.environ["WORKFLOW_FILE"], title, me_id)
        action, other = decide(me_id, my_key, artifact_ready(repo, tag), peers)
        print(f"peers={peers} -> {action} {other or ''}")
        if action != "wait":
            break
        time.sleep(20)
    else:
        print("older runs are still deciding; building anyway")
        action, other = "build", None

    url = f"https://github.com/{repo}/actions/runs/{other}" if other else ""
    if action == "build":
        print("Building this engine here.")
    elif action == "join":
        print(f"::notice::{tag} is already being built by {url}; waiting for it, then running this run's callback.")
    elif action == "ready":
        print(f"::notice::{tag} already exists; skipping the build.")
    else:
        print(f"::notice::{url} already builds {tag} with the same callback; nothing to do here.")
    output(build=str(action == "build").lower(),
           callback=str(action != "duplicate").lower(),
           join_run=other if action == "join" else "")


def cmd_wait(run_id):
    repo = os.environ["GITHUB_REPOSITORY"]
    while True:
        jobs = run_jobs(repo, run_id)
        build = next((j for j in jobs if j["name"] == "build"), None)
        if build and build["status"] == "completed":
            if build["conclusion"] == "success":
                print(f"engine built by run {run_id}")
                return
            sys.exit(f"the build in run {run_id} ended with '{build['conclusion']}'; "
                     "start this workflow again to retry")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    if sys.argv[1:2] == ["decide"]:
        cmd_decide()
    elif sys.argv[1:2] == ["wait"] and len(sys.argv) == 3:
        cmd_wait(int(sys.argv[2]))
    else:
        sys.exit("usage: engine_dedup.py decide | wait <run_id>")
