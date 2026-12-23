import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = load("build_marketplace", ROOT / "scripts/build-marketplace.py")
SHA = "a" * 40


class BuildMarketplaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.skill = {"name": "demo", "category": "engineering", "repo": "example/skills",
                      "commit": SHA, "path": "skills/demo", "description": "Demo skill.",
                      "invocation": "automatic", "agents": ["claude", "codex"]}
        self.lock = {"schema": 1, "skills": [self.skill],
                     "scanner": {"package": "cisco-ai-skill-scanner", "version": "2.3.4"}}
        self.first_party = {"name": "workflow", "source": "./workflow", "description": "Plans."}
        self.marketplace = {"name": "frjr17-skills", "owner": {"name": "frjr17"},
                            "plugins": [self.first_party]}

    def test_repo_marketplace_is_up_to_date(self):
        result = subprocess.run(["python3", str(ROOT / "scripts/build-marketplace.py"), "--check"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_picks_become_pinned_git_subdir_entries_after_first_party(self):
        out = build.build(self.marketplace, self.lock, ["demo"])
        self.assertEqual(out["plugins"][0], self.first_party)
        self.assertEqual(out["plugins"][1], {
            "name": "demo",
            "source": {"source": "git-subdir", "url": "https://github.com/example/skills.git",
                       "path": "skills/demo", "sha": SHA},
            "description": "Demo skill.", "keywords": ["engineering"]})

    def test_rebuild_replaces_old_picks_and_is_stable(self):
        once = build.build(self.marketplace, self.lock, ["demo"])
        self.assertEqual(build.render(build.build(once, self.lock, ["demo"])), build.render(once))
        self.assertEqual(build.build(once, self.lock, [])["plugins"], [self.first_party])

    def test_rejects_unknown_codex_only_and_colliding_picks(self):
        cases = {"missing": ["nope"], "codex-only": ["demo"], "collision": ["demo"]}
        for case, picks in cases.items():
            with self.subTest(case=case):
                skill, marketplace = dict(self.skill), json.loads(json.dumps(self.marketplace))
                if case == "codex-only":
                    skill["agents"] = ["codex"]
                if case == "collision":
                    marketplace["plugins"][0]["name"] = "demo"
                with self.assertRaises(ValueError):
                    build.build(marketplace, {**self.lock, "skills": [skill]}, picks)

    def test_read_picks_skips_comments_and_rejects_duplicates(self):
        path = self.base / "picks.txt"
        path.write_text("# heading\ndemo  # why\n\n# later\n")
        self.assertEqual(build.read_picks(path), ["demo"])
        path.write_text("demo\ndemo\n")
        with self.assertRaises(ValueError):
            build.read_picks(path)

    def test_check_folder_enforces_claude_ai_rules(self):
        folder = self.base / "skill"
        folder.mkdir()
        cases = {
            "demo-skill": [],
            "design_poster": ["skill name"],
            "claude-helper": ["skill name"],
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Demo.\n---\nBody\n")
                problems = build.check_folder(folder, {"SKILL.md"})
                self.assertEqual(len(problems), len(expected), problems)
        (folder / "SKILL.md").write_text("---\nname: demo\ndescription: Demo.\n---\n")
        self.assertEqual(build.check_folder(folder, {"SKILL.md", "bin"}), ["has bin"])

    def test_scan_reports_a_folder_that_would_not_load(self):
        def fake_extract(archive, prefix, destination):
            (destination / "SKILL.md").write_text("---\nname: bad_name\ndescription: x\n---\n")

        with patch.object(build.sync, "run"), \
                patch.object(build.sync, "fetch_commit", return_value=self.base), \
                patch.object(build.sync, "git", return_value=b"SKILL.md\n"), \
                patch.object(build.sync, "extract_skill", side_effect=fake_extract), \
                patch.object(build.sync, "scan_skill") as scan:
            self.assertEqual(build.scan(self.lock, ["demo"], "/bin/true"), 1)
            scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
