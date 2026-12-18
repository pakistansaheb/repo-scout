#!/usr/bin/env python3
"""repo-scout search: find and rank Claude Code skills, plugins and MCP servers on GitHub.

Usage:
  rank_repos.py --skills "ui ux design" "seo"     skills, plugins, MCP servers per need
  rank_repos.py --libs "2d game engine"           code libraries, when code is the foundation
  rank_repos.py --disk                            free space where things get installed
  rank_repos.py --sha owner/repo                  latest commit, to pin an install
  rank_repos.py --record owner/repo KIND WHERE PATH SHA   log an install
  rank_repos.py --installed                       show the install log

Add --fresh to skip the 7-day cache. Standard library only. Uses GITHUB_TOKEN or
`gh auth token` when available; without a token it stays under GitHub's limit of
10 searches a minute and returns partial results with a warning if limited.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home() / ".claude"
CACHE = HOME / "cache" / "repo-scout"
LOG = HOME / "repo-scout-installed.json"
CACHE_DAYS = 7
NOISE = re.compile(r"\b(scraper|crack|cheat|jailbreak|bypass|stealth|airdrop|wallet drainer|keylogger)\b", re.I)
RISKY = re.compile(r"\b(cookie|credential|password|token stealer|auto[- ]?login|unofficial api|selfbot|undetect)\w*", re.I)


def github_token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    if shutil.which("gh"):
        try:
            out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
            return out.stdout.strip() or None
        except Exception:
            return None
    return None


class GitHub:
    def __init__(self):
        self.token = github_token()
        self.calls = 0
        self.limited = False

    def get(self, path, params=None):
        if self.limited:
            return None
        if self.calls and not self.token:
            time.sleep(6.5)  # 10 unauthenticated searches a minute
        self.calls += 1
        url = "https://api.github.com" + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json", "User-Agent": "repo-scout",
            **({"Authorization": f"Bearer {self.token}"} if self.token else {})})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                self.limited = True
            return None
        except Exception:
            return None

    def search(self, query, per_page=15):
        data = self.get("/search/repositories", {"q": query + " archived:false", "per_page": per_page})
        return (data or {}).get("items", [])


def kind_of(repo):
    text = " ".join([repo["name"], repo.get("description") or "", " ".join(repo.get("topics") or [])]).lower()
    if "awesome" in repo["name"].lower() or text.startswith("awesome"):
        return "directory"
    if "mcp" in text and ("server" in text or "model context protocol" in text or "mcp-server" in text):
        return "mcp"
    if "plugin" in text and "claude" in text:
        return "plugin"
    if "skill" in text:
        return "skill"
    return "other"


def months_since(iso):
    when = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (dt.datetime.now(dt.timezone.utc) - when).days / 30.4


def score(repo, weights):
    stars = min(math.log10(repo["stargazers_count"] + 1) / 5, 1)
    recency = max(0.0, 1 - months_since(repo["pushed_at"]) / 18)
    issues = 1 - min(repo["open_issues_count"] / (repo["stargazers_count"] + 50), 1)
    forks = min(math.log10(repo["forks_count"] + 1) / 4, 1)
    parts = {"stars": stars, "recency": recency, "issues": issues, "forks": forks}
    return round(sum(parts[k] * w for k, w in weights.items()), 1)


def risk_flags(repo):
    flags = []
    text = (repo.get("description") or "") + " " + " ".join(repo.get("topics") or [])
    if RISKY.search(text):
        flags.append("touches logins or credentials")
    if not repo.get("license"):
        flags.append("no licence")
    if months_since(repo["pushed_at"]) > 12:
        flags.append("no updates for a year")
    if repo["stargazers_count"] < 25:
        flags.append("few users")
    if repo.get("fork"):
        flags.append("is a fork")
    return flags


def installed_names():
    names = set()
    for base in (HOME / "skills", Path.cwd() / ".claude" / "skills"):
        if base.is_dir():
            for p in base.rglob("SKILL.md"):
                names.add(p.parent.name.lower())
    plugins = HOME / "plugins" / "installed_plugins.json"
    try:
        for key in json.loads(plugins.read_text(encoding="utf-8")).get("plugins", {}):
            names.add(key.split("@")[0].lower())
    except Exception:
        pass
    try:
        for entry in json.loads(LOG.read_text(encoding="utf-8")):
            names.add(entry["repo"].split("/")[-1].lower())
    except Exception:
        pass
    return names


def norm(name):
    return re.sub(r"[-_ ]?(skill|skills|plugin|mcp|server|claude|code)s?$", "", name.lower().replace("_", "-")).strip("-")


def slim(repo, weights):
    return {
        "repo": repo["full_name"], "url": repo["html_url"], "kind": kind_of(repo),
        "about": (repo.get("description") or "")[:160], "stars": repo["stargazers_count"],
        "last_push": repo["pushed_at"][:10], "licence": (repo.get("license") or {}).get("spdx_id"),
        "repo_size_mb": max(round(repo["size"] / 1024, 1), 0.1) if repo.get("size") else None,  # whole repo with history; None = GitHub has not measured it
        "score": score(repo, weights), "risks": risk_flags(repo),
    }


def cached(key, fresh):
    path = CACHE / (hashlib.sha1(key.encode()).hexdigest()[:16] + ".json")
    if not fresh and path.exists() and time.time() - path.stat().st_mtime < CACHE_DAYS * 86400:
        return path, json.loads(path.read_text(encoding="utf-8"))
    return path, None


def skills_mode(needs, fresh):
    gh = GitHub()
    needs = needs[: 4 if gh.token else 3]
    path, hit = cached("skills|" + "|".join(sorted(n.lower() for n in needs)), fresh)
    if hit:
        hit["cached"] = True
        return hit
    weights = {"stars": 40, "recency": 30, "issues": 15, "forks": 15}
    found = {}
    for need in needs:
        for query in (f"{need} claude skill", f"{need} mcp server", f"{need} claude code plugin"):
            for repo in gh.search(query):
                if NOISE.search((repo.get("description") or "") + repo["name"]):
                    continue
                item = found.setdefault(repo["full_name"], slim(repo, weights) | {"matched_needs": []})
                if need not in item["matched_needs"]:
                    item["matched_needs"].append(need)
    have = {norm(n) for n in installed_names()}
    for item in found.values():
        item["already_installed"] = norm(item["repo"].split("/")[-1]) in have
        item["score"] += 5 * (len(item["matched_needs"]) - 1)
    ranked = sorted(found.values(), key=lambda r: r["score"], reverse=True)
    result = {
        "needs": needs,
        "tools": [r for r in ranked if r["kind"] in ("skill", "plugin", "mcp")][:8],
        "directories": [r for r in ranked if r["kind"] == "directory"][:3],
        "github_calls": gh.calls,
        "warning": "GitHub rate limit hit: results are partial" if gh.limited else None,
    }
    if not gh.limited:
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result), encoding="utf-8")
    return result


def libs_mode(needs, fresh):
    gh = GitHub()
    path, hit = cached("libs|" + "|".join(sorted(needs)), fresh)
    if hit:
        hit["cached"] = True
        return hit
    weights = {"stars": 45, "recency": 25, "issues": 15, "forks": 15}
    found = {}
    for need in needs[:4]:
        for repo in gh.search(f"{need} stars:>200"):
            if not NOISE.search(repo.get("description") or ""):
                found.setdefault(repo["full_name"], slim(repo, weights))
    result = {"needs": needs, "libraries": sorted(found.values(), key=lambda r: r["score"], reverse=True)[:8],
              "github_calls": gh.calls, "warning": "GitHub rate limit hit: results are partial" if gh.limited else None}
    if not gh.limited:
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result), encoding="utf-8")
    return result


def disk():
    out = {}
    for label, where in (("claude", HOME), ("project", Path.cwd())):
        usage = shutil.disk_usage(where if where.exists() else Path.home())
        out[label] = {"path": str(where), "free_gb": round(usage.free / 1e9, 1)}
    return out


def latest_sha(repo):
    data = GitHub().get(f"/repos/{repo}/commits", {"per_page": 1})
    return {"repo": repo, "sha": data[0]["sha"] if data else None}


def record(repo, kind, where, path, sha):
    entries = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    entries = [e for e in entries if e["repo"] != repo]
    entries.append({"repo": repo, "kind": kind, "where": where, "path": path, "sha": sha,
                    "installed": dt.date.today().isoformat()})
    LOG.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return {"logged": repo, "log": str(LOG)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skills", nargs="+", metavar="NEED")
    ap.add_argument("--libs", nargs="+", metavar="NEED")
    ap.add_argument("--disk", action="store_true")
    ap.add_argument("--sha", metavar="OWNER/REPO")
    ap.add_argument("--record", nargs=5, metavar=("REPO", "KIND", "WHERE", "PATH", "SHA"))
    ap.add_argument("--installed", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="ignore the 7-day cache")
    a = ap.parse_args()
    if a.skills:
        out = skills_mode(a.skills, a.fresh)
    elif a.libs:
        out = libs_mode(a.libs, a.fresh)
    elif a.sha:
        out = latest_sha(a.sha)
    elif a.record:
        out = record(*a.record)
    elif a.installed:
        out = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    elif a.disk:
        out = disk()
    else:
        ap.print_help()
        return
    if a.disk and not a.disk == out:
        out = {"result": out, "disk": disk()}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
