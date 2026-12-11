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
from activity_panel import draw_glyphs, render_activity

USERNAME = "brunoflma"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = (ROOT / "assets/lex-profile/activity-v4.svg", ROOT / "assets/lex-profile/activity-v4-mobile.svg")
ACTIVITY = tuple(ROOT / "assets/lex-profile" / name for name in ("project-stats.svg", "project-stats-mobile.svg"))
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


def compact_number(value):
    if value < 1000:
        return str(value)
    divisor, suffix = (1_000_000, "M") if value >= 1_000_000 else (1000, "k")
    return f"{value / divisor:.1f}".replace(".", ",") + suffix


def render(source, data):
    tree = ET.fromstring(source)
    atlas = glyph_atlas()
    mobile = tree.get("width") == "600"
    values = {"metric-projects": compact_number(data["projects"]),
              "metric-stars": compact_number(data["stars"]),
              "updated-at": "Atualizado em " + datetime.fromisoformat(data["as_of"]).strftime("%d/%m/%Y")}
    for index in range(3):
        item = data["recent"][index] if index < len(data["recent"]) else None
        name = item["name"] if item else "—"
        limit = 26 if mobile else 38
        values[f"recent-name-{index}"] = name if len(name) <= limit else name[:limit - 1] + "…"
        values[f"recent-date-{index}"] = datetime.fromisoformat(item["date"]).strftime("%d/%m") if item else ""
    for field, value in values.items():
        matches = tree.findall(f'.//{{{SVG}}}g[@id="{field}"]')
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one SVG field: {field}")
        target = matches[0]
        font = atlas[target.attrib["data-face"]]
        size = float(target.attrib["data-size"])
        x, y = float(target.attrib["data-x"]), float(target.attrib["data-y"])
        for child in list(target):
            target.remove(child)
        target.set("aria-label", value)
        draw_glyphs(target, value, font, size, x, y, target.attrib["data-color"], target.attrib["data-align"])
    title, desc = tree.find(f"{{{SVG}}}title"), tree.find(f"{{{SVG}}}desc")
    if title is None or desc is None:
        raise ValueError("Missing SVG title or description")
    title.text = f"Atividade pública: {data['projects']} projetos e {data['stars']} estrelas"
    stamp = datetime.fromisoformat(data["as_of"]).strftime("%d/%m/%Y")
    desc.text = (f"Consulta em {stamp}. Projetos públicos próprios, sem forks e sem o repositório do perfil. "
                 "Datas em America/Fortaleza. Fonte: GitHub API.")
    if data["recent"]:
        recent = ", ".join(f"{item['name']} ({datetime.fromisoformat(item['date']):%d/%m})" for item in data["recent"])
        desc.text += f" Envios recentes: {recent}."
    return ET.tostring(tree, encoding="unicode")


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
    rendered = {path: render(path.read_text(encoding="utf-8"), data) for path in ASSETS}
    for path in ACTIVITY:
        rendered[path] = render_activity(activity, glyph_atlas(), mobile=path.stem.endswith("-mobile"))
    readme = ROOT / "README.md"
    body = readme.read_text(encoding="utf-8")
    for path in (ASSETS[0], ACTIVITY[0]):
        tree = ET.fromstring(rendered[path])
        alt = tree.findtext(f"{{{SVG}}}title") + ". " + tree.findtext(f"{{{SVG}}}desc")
        pattern = rf'(<img src="\./assets/lex-profile/{re.escape(path.name)}" width="100%" alt=")[^"]*(">)'
        body, edits = re.subn(pattern, lambda m: m[1] + escape(alt, quote=True) + m[2], body)
        if edits != 1:
            raise ValueError(f"Expected one README image for {path.name}")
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
