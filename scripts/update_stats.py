from datetime import date
import json
import os
import re
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG_PATH = os.path.join(ROOT, "assets", "header.svg")
README_PATH = os.path.join(ROOT, "README.md")
TARGET_PATHS = (SVG_PATH, README_PATH)

STAT_PATTERN = re.compile(r"(<!--stat:([a-z0-9_]+)-->).*?(<!--/stat:\2-->)", re.S)

REPO_STAT_KEYS = {
    "bla": "bla_stars",
    "mu": "mu_stars",
    "botark": "botark_stars",
    "skyphone": "skyphone_stars",
    "codex-ppt": "codex_ppt_stars",
    "SYSU-Anything": "sysu_stars",
}


def fetch_json(url, headers=None):
    req_headers = {"User-Agent": "qybaihe-profile-updater"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all_own_repos(username="qybaihe"):
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    repos = []
    page = 1
    while True:
        batch = fetch_json(
            f"https://api.github.com/users/{username}/repos?per_page=100&page={page}&type=owner",
            headers=headers,
        )
        if not batch:
            break
        repos.extend(batch)
        page += 1
    return [r for r in repos if not r.get("fork")]


def format_compact(n):
    if n >= 1000:
        return f"{(n // 100) / 10:.1f}K+"
    return str(n)


def fetch_npm_label(package="bla-agents", start="2026-10-25"):
    end = date.today().isoformat()
    data = fetch_json(f"https://api.npmjs.org/downloads/range/{start}:{end}/{package}")
    total_dl = sum(d["downloads"] for d in data.get("downloads", []))
    return format_compact(total_dl) if total_dl > 0 else None


def replace_stat_markers(text, stats, seen_keys):
    def _sub(match):
        open_tag, key, close_tag = match.groups()
        if key not in stats or stats[key] is None:
            return match.group(0)
        seen_keys.add(key)
        return f"{open_tag}{stats[key]}{close_tag}"

    return STAT_PATTERN.sub(_sub, text)


def collect_stats():
    repos = fetch_all_own_repos("qybaihe")
    by_name = {r["name"]: r for r in repos}

    stats = {
        "total_stars": f"{sum(r['stargazers_count'] for r in repos):,}",
        "total_forks": f"{sum(r['forks_count'] for r in repos):,}",
        "total_repos": str(len(repos)),
    }

    for repo_name, stat_key in REPO_STAT_KEYS.items():
        stars = by_name.get(repo_name, {}).get("stargazers_count", 0)
        if stars:
            stats[stat_key] = f"{stars:,}"

    try:
        npm_label = fetch_npm_label()
        if npm_label:
            stats["npm_dl"] = npm_label
    except Exception as exc:
        print(f"Skipping npm update due to fetch error: {exc}")

    return stats


def main():
    stats = collect_stats()
    seen_keys = set()

    for path in TARGET_PATHS:
        with open(path, "r", encoding="utf-8") as f:
            original = f.read()
        updated = replace_stat_markers(original, stats, seen_keys)
        if updated != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(updated)
            print(f"Updated {os.path.relpath(path, ROOT)}")
        else:
            print(f"Unchanged {os.path.relpath(path, ROOT)}")

    missing = sorted(set(stats) - seen_keys)
    if missing:
        print(f"Warning: no <!--stat:...--> markers found for: {', '.join(missing)}")

    summary = ", ".join(f"{key}={stats[key]}" for key in sorted(stats))
    print(f"Telemetry refreshed: {summary}")


if __name__ == "__main__":
    main()
