# repo-scout

**Claude Code finds the right skills before it builds.**

Most people run Claude Code with almost nothing installed, while thousands of free skills, plugins and MCP servers sit on GitHub. repo-scout closes that gap. Ask for something new, like a website, game, logo or deck, and before it starts, Claude:

1. writes a one-line brief of what a professional result needs
2. reuses skills you already have
3. searches GitHub for skills, plugins and MCP servers that fill the gaps
4. checks the top picks for risks, size and what they pull in
5. shows you a table and **installs nothing without your yes**, pinned to a commit

```
> make me a website for my bakery

repo-scout: one-page bakery site: menu, gallery, hours, map, mobile-first, findable on Google.
Already installed: ui-ux-pro-max ✓, scroll-craft ✓
Gap: seo

| Tool                       | Adds                     | ⭐     | Pushed     | Size   | Risks |
|----------------------------|--------------------------|--------|------------|--------|-------|
| zubair-trabzada/geo-seo-claude | SEO and AI-search audit | 12.3k | 2026-12    | 2 MB   | none  |

Install to this project or globally?
```

## Install

Needs Python 3.9+ and Claude Code. Nothing else.

```bash
git clone https://github.com/pakistansaheb/repo-scout
cd repo-scout
python install.py
```

Restart Claude Code. To remove it: `python install.py --remove`.

## How it decides when to run

A small `UserPromptSubmit` hook reads each prompt locally (no network, a few milliseconds, never blocks). It adds a note only when you ask to **create** a **deliverable**: "build a snake game", "design a leaflet", "can u make an extension".

It stays quiet for questions ("how do I make a website"), edits ("make it bigger", "change the logo colour") and anything in `excludes.txt`. Words for your own private tasks go in `excludes.local.txt`, which is never committed.

## The search

```bash
python ~/.claude/skills/repo-scout/scripts/rank_repos.py --skills "website" "seo" --disk
```

- Searches GitHub for skills, plugins and MCP servers for each need (3 searches a need).
- Ranks them on stars, recent activity, open issues and forks, and sorts them into skill, plugin, MCP server or directory (awesome lists).
- Flags risks: logins or credentials, no licence, no updates for a year, few users, forks.
- Marks what you already have installed.
- Caches results for 7 days. Uses `GITHUB_TOKEN` or `gh auth token` if present, and stays under GitHub's limits without one.
- `--libs` finds code libraries, `--sha` pins an install, and `--record` and `--installed` keep a log of what went where.

Standard library Python only. MIT licence.
