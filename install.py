#!/usr/bin/env python3
"""Install repo-scout: copies the skill to ~/.claude/skills/repo-scout and adds its
UserPromptSubmit hook to ~/.claude/settings.json (backed up first).

  python install.py            install or update
  python install.py --remove   remove the skill and the hook
"""
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLAUDE = Path.home() / ".claude"
TARGET = CLAUDE / "skills" / "repo-scout"
SETTINGS = CLAUDE / "settings.json"
MARK = "repo-scout/scripts/detect_new_project.py"


def load_settings():
    if SETTINGS.exists():
        backup = SETTINGS.with_name(f"settings.backup-{time.strftime('%Y%m%d-%H%M%S')}.json")
        shutil.copy2(SETTINGS, backup)
        print("Backed up settings to", backup)
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    return {}


def strip_hook(settings):
    groups = settings.get("hooks", {}).get("UserPromptSubmit", [])
    kept = []
    for g in groups:
        g["hooks"] = [h for h in g.get("hooks", []) if MARK not in h.get("command", "")]
        if g["hooks"]:
            kept.append(g)
    if "hooks" in settings:
        settings["hooks"]["UserPromptSubmit"] = kept
        if not kept:
            del settings["hooks"]["UserPromptSubmit"]


def main():
    remove = "--remove" in sys.argv
    settings = load_settings()
    strip_hook(settings)
    keep = None
    local = TARGET / "excludes.local.txt"
    if local.exists():
        keep = local.read_text(encoding="utf-8")
    if TARGET.exists():
        shutil.rmtree(TARGET)
    if remove:
        print("Removed", TARGET)
    else:
        shutil.copytree(HERE / "skill", TARGET, ignore=shutil.ignore_patterns("__pycache__"))
        if keep is not None:
            local.write_text(keep, encoding="utf-8")
        # Full path to this Python: "python3" on Windows often opens the Microsoft Store.
        python = Path(sys.executable).as_posix()
        script = (TARGET / "scripts" / "detect_new_project.py").as_posix()
        settings.setdefault("hooks", {}).setdefault("UserPromptSubmit", []).append(
            {"hooks": [{"type": "command", "command": f'"{python}" "{script}"', "timeout": 5}]})
        print("Installed skill to", TARGET)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    print("Hook", "removed from" if remove else "added to", SETTINGS)
    if not remove:
        print("Restart Claude Code, then ask it to make something new.")


if __name__ == "__main__":
    main()
