#!/usr/bin/env python3
"""UserPromptSubmit hook for repo-scout.

Reads the hook JSON on stdin. When the prompt asks Claude to create or design
something new, prints a note telling Claude to run repo-scout first. Otherwise
prints nothing. Standard library only, no network, never blocks a prompt.
"""
import json
import re
import sys
from pathlib import Path

CREATE = [
    "make", "build", "create", "design", "draft", "generate", "develop", "code",
    "set up", "setup", "spin up", "put together", "start", "launch", "prototype",
    "write", "craft", "produce", "mock up", "mockup",
]
DELIVERABLES = [
    "website", "web site", "site", "landing page", "homepage", "web page", "page",
    "web app", "app", "application", "game", "leaflet", "flyer", "poster",
    "brochure", "logo", "brand", "branding", "deck", "slides", "presentation",
    "pitch", "dashboard", "tool", "bot", "chatbot", "agent", "extension",
    "plugin", "skill", "mcp server", "feature", "api", "saas", "platform",
    "portal", "cli", "script", "pipeline", "automation", "workflow",
    "newsletter", "email campaign", "banner", "thumbnail", "infographic",
    "store", "shop", "portfolio", "blog", "chart", "diagram", "prototype",
    "component", "library", "template", "video", "animation", "icon",
]
# A prompt that opens like a question is a question, even if it names a deliverable.
QUESTION_OPENERS = (
    "what", "whats", "what's", "why", "how", "where", "when", "who", "which",
    "is", "are", "does", "did", "explain", "tell me about", "should i",
)
# Edit and fix language: work on something that already exists.
EDIT = [
    "fix", "change", "rename", "tweak", "update", "edit", "adjust", "resize",
    "move", "remove", "delete", "debug", "refactor", "correct", "revert",
    "make it", "make this", "make that", "make them", "make the", "improve",
    "polish", "shorten", "lengthen", "swap", "replace", "recolor", "recolour",
    "again", "redo", "re-do",
]
NOTE = (
    "repo-scout: the user is asking for something new to be created. REQUIRED FIRST STEP: "
    "call the Skill tool with skill \"repo-scout\" before any other tool call, including "
    "guides, planning, writing files or publishing, and follow it. It writes a one-line brief, "
    "reuses installed skills, searches GitHub for skills, plugins or MCP servers that fill "
    "real gaps, and installs nothing without the user's yes. Only skip it if the message is "
    "plainly a question or an edit to existing work."
)


def has(text, phrase):
    return re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", text) is not None


def first_index(text, phrases):
    hits = [m.start() for p in phrases
            for m in [re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text)] if m]
    return min(hits) if hits else -1


def local_excludes():
    """Words that must never trigger, kept in a file that is not shared (e.g. house tasks)."""
    words = []
    for name in ("excludes.txt", "excludes.local.txt"):
        path = Path(__file__).resolve().parent.parent / name
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.split("#", 1)[0].strip().lower()
                if line:
                    words.append(line)
    return words


def should_fire(prompt, excludes=None):
    text = " ".join(prompt.lower().split())
    if not text or len(text) > 4000:
        return False
    text = re.sub(r"^(ok(ay)?|yo|hey|right|so|now|pls|please|bro(ski)?|can (you|u)|could (you|u)|i want (you )?to|i need( you)? to|let'?s|lets)[ ,]+", "", text)
    text = re.sub(r"^(ok(ay)?|please|pls|can (you|u)|could (you|u))[ ,]+", "", text)
    if text.startswith(QUESTION_OPENERS) and not text.startswith(("how about", "what if we make")):
        return False
    if any(has(text, w) for w in (excludes if excludes is not None else local_excludes())):
        return False
    verb = first_index(text, CREATE)
    if verb < 0:
        return False
    edit = first_index(text, EDIT)
    if 0 <= edit <= verb + 12:  # "make it bigger", "fix and make ..." -> an edit
        return False
    tail = text[verb:verb + 140]
    return any(has(tail, d) for d in DELIVERABLES)


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        if should_fire(str(data.get("prompt", ""))):
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit", "additionalContext": NOTE}}))
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
