import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone

OWNER = os.environ.get("GH_OWNER", "Maady012")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

REPOS = [
    {"name": "kick-nuvio-addon", "category": "Streaming & Media"},
    {"name": "nuvio-catalog-addon", "category": "Streaming & Media"},
    {"name": "torrentx-nuvio-addon", "category": "Streaming & Media"},
    {"name": "MaddyFusion", "category": "Streaming & Media"},
    {"name": "maddytvboom", "category": "Streaming & Media"},
    {"name": "maddytv-iptv", "category": "Streaming & Media"},
    {"name": "tamilmv-bot", "category": "Bots"},
    {"name": "kick-tg-bot", "category": "Bots"},
    {"name": "ankergames-discord-bot", "category": "Bots"},
]


def api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "project-status-dashboard",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_failed_details(repo_name, run_id):
    try:
        jobs_data = api_get(
            f"https://api.github.com/repos/{OWNER}/{repo_name}/actions/runs/{run_id}/jobs"
        )
        failed_steps = []
        for job in jobs_data.get("jobs", []):
            if job.get("conclusion") == "failure":
                bad_steps = [
                    s.get("name")
                    for s in job.get("steps", [])
                    if s.get("conclusion") == "failure"
                ]
                if bad_steps:
                    failed_steps.append(f"{job.get('name')}: {', '.join(bad_steps)}")
                else:
                    failed_steps.append(job.get("name", "Unknown job"))
        return " | ".join(failed_steps) if failed_steps else "Workflow failed (check logs)"
    except Exception:
        return "Workflow failed (check logs)"


def calc_duration(start_iso, end_iso):
    if not start_iso or not end_iso:
        return None
    try:
        start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
        secs = int((end - start).total_seconds())
        if secs < 60:
            return f"{secs}s"
        mins, s = divmod(secs, 60)
        if mins < 60:
            return f"{mins}m {s}s"
        hrs, m = divmod(mins, 60)
        return f"{hrs}h {m}m"
    except Exception:
        return None


def main():
    results = []
    for repo in REPOS:
        name = repo["name"]
        entry = {
            "name": name,
            "category": repo["category"],
            "repo_url": f"https://github.com/{OWNER}/{name}",
            "status": "unknown",
            "workflow": None,
            "event": None,
            "last_run": None,
            "duration": None,
            "run_url": None,
            "error": None,
        }
        try:
            data = api_get(
                f"https://api.github.com/repos/{OWNER}/{name}/actions/runs?per_page=1"
            )
            runs = data.get("workflow_runs", [])
            if not runs:
                entry["status"] = "inactive"
            else:
                run = runs[0]
                raw_status = run.get("status")
                conclusion = run.get("conclusion")
                if raw_status in ("in_progress", "queued", "waiting"):
                    entry["status"] = "running"
                elif conclusion == "success":
                    entry["status"] = "passing"
                elif conclusion in ("failure", "timed_out", "startup_failure"):
                    entry["status"] = "failing"
                    entry["error"] = get_failed_details(name, run.get("id"))
                elif conclusion == "cancelled":
                    entry["status"] = "cancelled"
                else:
                    entry["status"] = conclusion or raw_status or "unknown"

                entry["workflow"] = run.get("name")
                entry["event"] = run.get("event")
                entry["last_run"] = run.get("created_at")
                entry["run_url"] = run.get("html_url")
                if raw_status == "completed":
                    entry["duration"] = calc_duration(
                        run.get("run_started_at") or run.get("created_at"),
                        run.get("updated_at"),
                    )
        except urllib.error.HTTPError as e:
            entry["status"] = "error"
            entry["error"] = f"HTTP {e.code}: {e.reason}"
        except Exception as e:
            entry["status"] = "error"
            entry["error"] = str(e)

        results.append(entry)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "owner": OWNER,
        "projects": results,
    }
    with open("status.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Updated status.json with {len(results)} projects.")


if __name__ == "__main__":
    main()
