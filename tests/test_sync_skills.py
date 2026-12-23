import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync = load("sync", ROOT / "scripts/sync-skills.py")
inventory = load("inventory", ROOT / "skill-audit/skills/skill-audit/scripts/inventory.py")


class SkillSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / "repo"
        self.source.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        skill = self.source / "skills/demo"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: demo\ndescription: Demonstrate safe skill integration.\n"
            "allowed-tools: Bash\n---\nRead the local reference.\n")
        (skill / "references").mkdir()
        (skill / "references/guide.md").write_text("Reference text.\n")
        # Some upstream repositories exclude native skills from ZIP exports.
        (self.source / ".gitattributes").write_text("/skills export-ignore\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Fixture")
        self.entry = {"name": "demo", "repo": "example/demo",
                      "commit": self.git("rev-parse", "HEAD").strip(),
                      "path": "skills/demo", "category": "engineering",
                      "description": "Demonstrate safe skill integration.",
                      "invocation": "automatic", "agents": ["claude", "codex"]}
        self.manifest = {"schema": 1,
                         "scanner": {"package": "cisco-ai-skill-scanner", "version": "2.3.4"},
                         "skills": [self.entry]}
        self.roots = {a: self.base / a / "skills" for a in sync.AGENTS}
        self.cache = self.base / "cache"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.source), *args], text=True)

    def install(self, scanner="/bin/true"):
        with patch.object(sync, "fetch_commit", return_value=self.source / ".git"):
            return sync.install(self.manifest, self.cache, self.roots, scanner)

    def test_catalog_valid(self):
        data = sync.read_manifest(ROOT / "skills.lock.json")
        self.assertGreaterEqual(len(data["skills"]), 40)
        self.assertTrue(any(e["name"] == "impeccable" and e["paths"] for e in data["skills"]))

    def test_pinned_install_and_permission_neutral_adapter(self):
        self.assertEqual(self.install(), 0)
        for agent, root in self.roots.items():
            link = root / "demo"
            self.assertTrue(link.is_symlink())
            self.assertNotIn("allowed-tools:", (link / "SKILL.md").read_text())
            self.assertIn("allowed-tools: Bash", (link / "UPSTREAM.md").read_text())
            self.assertEqual((link / "references/guide.md").read_text(), "Reference text.\n")
        self.assertEqual(self.install(), 0)

    def test_scan_failure_revokes_only_managed_links(self):
        self.assertEqual(self.install(), 0)
        manual = self.roots["claude"] / "unrelated"
        manual.mkdir()
        scanner = self.base / "scanner"
        scanner.write_text('#!/bin/sh\n[ "$1" = "--help" ]\n')
        scanner.chmod(0o755)
        self.assertEqual(self.install(str(scanner)), 1)
        self.assertFalse((self.roots["claude"] / "demo").is_symlink())
        self.assertFalse((self.roots["codex"] / "demo").is_symlink())
        self.assertTrue(manual.is_dir())

    def test_scanner_preflight_failure_does_not_fetch_or_scan_each_skill(self):
        with patch.object(sync, "fetch_commit") as fetch:
            self.assertEqual(sync.install(self.manifest, self.cache, self.roots, "/bin/false"), 1)
            fetch.assert_not_called()

    def test_scanner_uses_compatible_python(self):
        with patch.object(sync.shutil, "which", return_value="/usr/bin/uvx"):
            self.assertEqual(sync.scanner_command(self.manifest, None),
                             ["/usr/bin/uvx", "--python", "3.12", "--from",
                              "cisco-ai-skill-scanner==2.3.4", "skill-scanner"])

    def test_unmanaged_collision_preserved(self):
        manual = self.roots["claude"] / "demo"
        manual.mkdir(parents=True)
        (manual / "SKILL.md").write_text("Manual skill.")
        self.assertEqual(self.install(), 1)
        self.assertEqual((manual / "SKILL.md").read_text(), "Manual skill.")
        self.assertTrue((self.roots["codex"] / "demo").is_symlink())

    def test_explicit_metadata_preserved_in_both_agents(self):
        self.entry["invocation"] = "explicit"
        self.assertEqual(self.install(), 0)
        for root in self.roots.values():
            self.assertIn("disable-model-invocation: true", (root / "demo/SKILL.md").read_text())
        self.assertIn("allow_implicit_invocation: false",
                      (self.roots["codex"] / "demo/agents/openai.yaml").read_text())

    def test_source_explicit_only_not_weakened(self):
        p = self.base / "manual"
        p.mkdir()
        (p / "SKILL.md").write_text("---\nname: demo\ndescription: Manual.\n"
                                   "disable-model-invocation: true\n---\nBody")
        self.assertTrue(sync.wrap_skill(p, self.entry, "codex"))
        self.assertIn("allow_implicit_invocation: false", (p / "agents/openai.yaml").read_text())

    def test_removed_entry_unlinks_old_skill(self):
        self.assertEqual(self.install(), 0)
        self.manifest["skills"] = []
        self.assertEqual(self.install(), 0)
        self.assertFalse((self.roots["codex"] / "demo").is_symlink())

    def test_archive_rejects_symlink_and_traversal(self):
        for name, symlink in [("skills/demo/link", True), ("skills/demo/../../bad", False)]:
            with self.subTest(name=name):
                data = io.BytesIO()
                with tarfile.open(fileobj=data, mode="w") as archive:
                    item = tarfile.TarInfo(name)
                    if symlink:
                        item.type = tarfile.SYMTYPE
                        item.linkname = "/etc/passwd"
                        archive.addfile(item)
                    else:
                        item.size = 1
                        archive.addfile(item, io.BytesIO(b"x"))
                with self.assertRaises(ValueError):
                    sync.extract_skill(data.getvalue(), self.entry["path"], self.base / "out")

    def test_inventory_sees_linked_skills_and_codex_manual_policy(self):
        self.entry["invocation"] = "explicit"
        self.assertEqual(self.install(), 0)
        rows = inventory.collect([str(self.roots["codex"])])
        self.assertEqual([r["name"] for r in rows], ["demo"])
        self.assertTrue(rows[0]["user_invoked_only"])

    def test_bad_pin_rejected(self):
        self.entry["commit"] = "main"
        path = self.base / "bad.json"
        path.write_text(json.dumps(self.manifest))
        with self.assertRaises(ValueError):
            sync.read_manifest(path)


if __name__ == "__main__":
    unittest.main()
