#!/usr/bin/env python3
"""Add the catalog skills picked in chat-skills.txt to the marketplace, pinned to their commits.

Each pick becomes one marketplace entry with a git-subdir source: the upstream skill folder at the
commit skills.lock.json pins. Nothing upstream is copied into this repo. An upstream folder with
SKILL.md at its root loads as a single-skill plugin, so claude.ai (chat, Cowork) and Claude Code
can install it from this marketplace. First-party entries (relative sources) are kept as they are.

  build-marketplace.py            rewrite .claude-plugin/marketplace.json
  build-marketplace.py --check    fail if marketplace.json is out of date (CI)
  build-marketplace.py --scan     fetch each pick at its pin, check it loads, scan it (CI)
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE = ROOT / ".claude-plugin/marketplace.json"
PICKS = ROOT / "chat-skills.txt"
LOCK = ROOT / "skills.lock.json"
# claude.ai's skill name rule: lowercase letters, digits and hyphens, without these words.
SKILL_NAME = re.compile(r"[a-z0-9-]{1,64}")
RESERVED_WORDS = ("claude", "anthropic")
# claude.ai and Cowork refuse a plugin with a top-level bin/; the rest would turn a skill into
# a plugin that runs code (hooks, MCP servers) or loads more skills than the one picked.
REFUSED_TOP_LEVEL = ("bin", "hooks", ".mcp.json", ".lsp.json", "skills", ".claude-plugin", "monitors")


def load_sync():
    spec = importlib.util.spec_from_file_location("sync_skills", ROOT / "scripts/sync-skills.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync = load_sync()


def read_picks(path):
    """One catalog name per line; '#' starts a comment."""
    picks = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        name = line.split("#", 1)[0].strip()
        if not name:
            continue
        if name in picks:
            raise ValueError(f"{path.name}:{number}: {name} is listed twice")
        picks.append(name)
    return picks


def generated(entry):
    """Entries this script writes; every other entry is first-party and left alone."""
    source = entry.get("source")
    return isinstance(source, dict) and source.get("source") == "git-subdir"


def chat_entry(skill):
    entry = {
        "name": skill["name"],
        "source": {
            "source": "git-subdir",
            "url": f'https://github.com/{skill["repo"]}.git',
            "path": skill["path"],
            "sha": skill["commit"],
        },
        "description": skill["description"],
    }
    if skill.get("category"):
        entry["keywords"] = [skill["category"]]
    return entry


def build(marketplace, lock, picks):
    catalog = {skill["name"]: skill for skill in lock["skills"]}
    first_party = [entry for entry in marketplace["plugins"] if not generated(entry)]
    taken = {entry["name"] for entry in first_party}
    entries = []
    for name in picks:
        skill = catalog.get(name)
        if skill is None:
            raise ValueError(f"{name}: not in skills.lock.json")
        if "claude" not in skill["agents"]:
            raise ValueError(f"{name}: the catalog limits it to {', '.join(skill['agents'])}")
        if skill.get("paths", {}).get("claude", skill["path"]) != skill["path"]:
            raise ValueError(f"{name}: has a Claude-specific path; add it by hand")
        if name in taken:
            raise ValueError(f"{name}: a first-party plugin already uses this name")
        entries.append(chat_entry(skill))
    return {**marketplace, "plugins": first_party + entries}


def render(marketplace):
    return json.dumps(marketplace, indent=2, ensure_ascii=False) + "\n"


def check_folder(path, top_level):
    """The pinned folder must load in claude.ai as one skill."""
    problems = [f"has {name}" for name in REFUSED_TOP_LEVEL if name in top_level]
    raw = (path / "SKILL.md").read_text(encoding="utf-8")
    front = raw.split("---", 2)
    if len(front) != 3 or front[0].strip():
        return problems + ["SKILL.md has no frontmatter"]
    found = re.search(r"(?m)^name:\s*['\"]?([^'\"\n]*?)['\"]?\s*$", front[1])
    name = found.group(1) if found else ""
    if not SKILL_NAME.fullmatch(name) or any(word in name for word in RESERVED_WORDS):
        problems.append(f"skill name {name!r} breaks claude.ai's rule "
                        "(lowercase letters, digits and hyphens, no 'claude' or 'anthropic')")
    found = re.search(r"(?m)^description:\s*(.+)$", front[1])
    if not found or len(found.group(1).strip()) > 1024:
        problems.append("description missing or over 1,024 characters")
    return problems


def scan(lock, picks, scanner_override=None):
    catalog = {skill["name"]: skill for skill in lock["skills"]}
    scanner = sync.scanner_command(lock, scanner_override)
    sync.run(scanner + ["--help"], capture=True, timeout=300)
    failed = []
    with tempfile.TemporaryDirectory(prefix="chat-skills-") as work:
        cache = Path(work)
        for name in picks:
            skill = catalog[name]
            try:
                repo = sync.fetch_commit(cache, skill)
                archive = sync.git(repo, "archive", "--format=tar", "--prefix=" + skill["path"] + "/",
                                   skill["commit"] + ":" + skill["path"], capture=True)
                top_level = set(sync.git(repo, "ls-tree", "--name-only",
                                         skill["commit"] + ":" + skill["path"],
                                         capture=True).decode().split())
                path = cache / "skills" / name
                path.mkdir(parents=True)
                sync.extract_skill(archive, skill["path"], path)
                problems = check_folder(path, top_level)
                if problems:
                    raise ValueError("; ".join(problems))
                sync.scan_skill(scanner, path, cache / "reports" / (name + ".json"))
                print(f"ok: {name}", flush=True)
            except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as exc:
                failed.append(name)
                print(f"FAILED: {name}: {exc}", file=sys.stderr, flush=True)
    print(f"Chat skills: {len(picks) - len(failed)} passed, {len(failed)} failed.", flush=True)
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if marketplace.json is out of date")
    mode.add_argument("--scan", action="store_true", help="fetch, check and scan every pick")
    parser.add_argument("--scanner", help="path to a trusted local scanner (overrides pinned uvx)")
    args = parser.parse_args()
    try:
        lock = sync.read_manifest(LOCK)
        picks = read_picks(PICKS)
        current = MARKETPLACE.read_text(encoding="utf-8")
        expected = render(build(json.loads(current), lock, picks))
        if args.scan:
            return scan(lock, picks, args.scanner)
        if args.check:
            if current != expected:
                print("marketplace.json is out of date: run scripts/build-marketplace.py", file=sys.stderr)
                return 1
            print("marketplace.json is up to date.")
            return 0
        MARKETPLACE.write_text(expected, encoding="utf-8")
        print(f"marketplace.json: {len(picks)} catalog skill(s) listed for chat.")
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"build-marketplace: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
