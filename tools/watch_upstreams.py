"""Poll each catalog upstream and dispatch the update workflow only on a real release change.

Runs on this machine with the already-signed-in `gh` CLI: no extra token, no secret file.
One GitHub API call per upstream (max 5 releases each), then at most one workflow dispatch.

    python tools/watch_upstreams.py            # poll, dispatch if anything changed
    python tools/watch_upstreams.py --dry-run  # report only, never dispatch
"""
import argparse
import concurrent.futures
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_source

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".upstream-watch.json"
LOCK = ROOT / ".upstream-watch.lock"
WORKFLOW = "update-source.yml"
# Releasing more often than this would just queue runs behind each other.
MIN_DISPATCH_GAP = 600


def gh_binary():
    """Scheduled tasks do not always inherit the interactive shell PATH."""
    found = shutil.which("gh")
    if found:
        return found
    for candidate in (Path.home() / "scoop/shims/gh.exe",
                      Path("C:/Program Files/GitHub CLI/gh.exe")):
        if candidate.exists():
            return str(candidate)
    sys.exit("gh CLI not found; run `gh auth status` in a normal shell first")


def gh(*args, timeout=25):
    return subprocess.run([gh_binary(), *args], capture_output=True, text=True,
                          timeout=timeout, check=True).stdout


def signature(cfg):
    """Newest stable and newest overall release; both move when upstream publishes."""
    if cfg.get("homepage"):
        # AvPlay publishes on its own site instead of a GitHub release list.
        tag = build_source.avplay_releases(cfg["homepage"])[0]["tag_name"]
        return [tag, tag]
    releases = json.loads(gh("api", f"repos/{cfg['repo']}/releases?per_page=5"))
    usable = [r for r in releases if not r.get("draft")]
    stable = [r for r in usable if not r.get("prerelease")]
    return [stable[0]["tag_name"] if stable else None,
            usable[0]["tag_name"] if usable else None]


def poll(cfg):
    try:
        return cfg["repo"], signature(cfg)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip().splitlines()
        return cfg["repo"], {"error": detail[-1] if detail else exc.returncode}


def workflow_busy():
    runs = json.loads(gh("run", "list", "--workflow", WORKFLOW, "--limit", "3",
                         "--json", "status", "--jq", "."))
    return any(run["status"] in ("in_progress", "queued", "requested") for run in runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 1800:
        print("another watcher run is still active; skipping")
        return 0
    LOCK.write_text(str(time.time()), encoding="utf-8")
    try:
        previous = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            current = dict(pool.map(poll, build_source.APPS))

        changed, unknown = [], []
        for repo, value in current.items():
            if isinstance(value, dict):
                unknown.append(repo)
            elif repo in previous and previous[repo] != value:
                changed.append(f"{repo}: {previous[repo]} -> {value}")
        new = [repo for repo in current if repo not in previous and not isinstance(current[repo], dict)]

        baseline = not previous
        if not baseline:
            if changed:
                print("changed:\n  " + "\n  ".join(changed))
            else:
                print("no upstream release changed")
        if unknown:
            print("could not read: " + ", ".join(unknown))
        if new:
            print("new entries tracked: " + ", ".join(new))

        if args.dry_run or baseline or not changed:
            if not args.dry_run:
                STATE.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            return 0

        last = STATE.with_suffix(".dispatched").stat().st_mtime if STATE.with_suffix(".dispatched").exists() else 0
        if time.time() - last < MIN_DISPATCH_GAP:
            print(f"dispatched {int(time.time() - last)}s ago; waiting before the next one")
            STATE.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            return 0
        if workflow_busy():
            print("update workflow already running; it will pick this up")
            STATE.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            return 0

        gh("workflow", "run", WORKFLOW, "--ref", "main")
        STATE.with_suffix(".dispatched").write_text(str(time.time()), encoding="utf-8")
        STATE.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("dispatched " + WORKFLOW)
        return 0
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
