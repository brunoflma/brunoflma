"""Refresh the responsive metrics panels from GitHub's public repositories endpoint."""
import argparse
from collections import Counter
from functools import cache
from html import escape
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from activity_panel import render_activity

USERNAME = "brunoflma"
ROOT = Path(__file__).resolve().parents[1]
ACTIVITY = tuple(ROOT / "assets/lex-profile" / name for name in ("project-stats-v3.svg", "project-stats-v3-mobile.svg"))
LOCAL_ZONE = timezone(timedelta(hours=-3))  # America/Fortaleza
SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def github_json(path, **params):
    headers = {"User-Agent": "brunoflma-profile", "Accept": "application/vnd.github+json"}
    if token := os.environ.get("PROFILE_GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    url = "https://api.github.com/" + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as response:
        return json.load(response)


def paginated(path, **params):
    for page in range(1, 101):
        batch = github_json(path, per_page=100, page=page, **params)
        if not isinstance(batch, list):
            raise TypeError("Expected a list from GitHub")
        yield from batch
        if len(batch) < 100:
            return
    raise ValueError("GitHub pagination limit reached")


def fetch_repositories():
    return list(paginated(f"users/{USERNAME}/repos", type="owner"))


def public_projects(repositories):
    return [
        r for r in repositories
        if r.get("visibility") == "public"
        and r.get("private") is False
        and r.get("owner", {}).get("login", "").lower() == USERNAME
        and r.get("fork") is False
        and r["name"].lower() != USERNAME
    ]


def summarize(repositories, today):
    projects = public_projects(repositories)
    recent = sorted(
        (r for r in projects if not r.get("archived") and r.get("pushed_at")),
        key=lambda r: (r["pushed_at"], r["name"]), reverse=True,
    )[:3]
    return {"projects": len(projects), "stars": sum(r["stargazers_count"] for r in projects),
            "recent": [{"name": r["name"], "date": datetime.fromisoformat(
                r["pushed_at"].replace("Z", "+00:00")).astimezone(LOCAL_ZONE).date().isoformat()} for r in recent],
            "as_of": today.isoformat()}


def streaks(days, today):
    current = longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    if previous in (today, today - timedelta(days=1)):
        current = run
    return current, longest


def project_activity(repositories, today):
    first = today - timedelta(days=364)
    since = datetime.combine(first, time.min, LOCAL_ZONE).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    days = set()
    active_projects = set()
    counts = {"commits": 0, "prs": 0, "issues": 0}
    languages = Counter()

    def record(project, kind, timestamp):
        day = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(LOCAL_ZONE).date()
        if first <= day <= today:
            counts[kind] += 1
            days.add(day)
            active_projects.add(project)

    for repo in public_projects(repositories):
        path = f"repos/{USERNAME}/{urllib.parse.quote(repo['name'], safe='')}"
        languages.update(github_json(path + "/languages"))
        try:
            for item in paginated(path + "/commits", author=USERNAME, since=since):
                record(repo["name"], "commits", item["commit"]["committer"]["date"])
        except urllib.error.HTTPError as error:
            if error.code != 409 or "repository is empty" not in error.read().decode().lower():
                raise
        for item in paginated(path + "/issues", state="all", creator=USERNAME, since=since):
            record(repo["name"], "prs" if "pull_request" in item else "issues", item["created_at"])

    current, longest = streaks(days, today)
    return {**counts, "current": current, "longest": longest, "active_projects": len(active_projects),
            "languages": dict(languages)}


@cache
def glyph_atlas():
    return json.loads((ROOT / "scripts/profile-glyphs.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Update the local SVG panels and README descriptions")
    mode.add_argument("--check", action="store_true", help="Fail when a panel needs refreshing")
    args = parser.parse_args()
    today = datetime.now(LOCAL_ZONE).date()
    repositories = fetch_repositories()
    data = summarize(repositories, today)
    activity = project_activity(repositories, today)
    rendered = {path: render_activity(data, activity, glyph_atlas(), mobile=path.stem.endswith("-mobile"))
                for path in ACTIVITY}
    readme = ROOT / "README.md"
    tree = ET.fromstring(rendered[ACTIVITY[0]])
    alt = tree.findtext(f"{{{SVG}}}title") + ". " + tree.findtext(f"{{{SVG}}}desc")
    pattern = rf'(<img src="\./assets/lex-profile/{re.escape(ACTIVITY[0].name)}" width="100%" alt=")[^"]*(">)'
    body, edits = re.subn(pattern, lambda m: m[1] + escape(alt, quote=True) + m[2], readme.read_text(encoding="utf-8"))
    if edits != 1:
        raise ValueError("Expected one activity image in the profile README")
    rendered[readme] = body
    # Publish a single snapshot only after all requests and renders succeed.
    changed = [path for path, content in rendered.items() if not path.exists() or path.read_text(encoding="utf-8") != content]
    if args.write:
        for path in changed:
            path.write_text(rendered[path], encoding="utf-8", newline="\n")
    print(json.dumps({**data, **activity, "changed_files": len(changed)}, ensure_ascii=True))
    if args.check and changed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
