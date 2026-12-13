"""Change files: a pull request adds changes/<branch>.md; the version workflow folds them into CHANGELOG.md and sets
the version everywhere (scripts/bump.py)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import bump  # noqa: E402

LOG = "# Changelog\n\n## Unreleased\n\n## 0.24.2 (2026-12-05)\n- Size budget.\n"


class Bump(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        files = {".claude-plugin/plugin.json": '{\n  "name": "trustwright",\n  "version": "0.24.2",\n}\n',
                 "CHANGELOG.md": LOG}
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes(text.encode("utf-8"))
        (self.root / "changes").mkdir()

    def change(self, name, text):
        (self.root / "changes" / name).write_bytes(text.encode("utf-8"))

    def test_the_repository_itself_passes_the_check(self):
        problems, version = bump.check()
        self.assertEqual(problems, [])
        self.assertEqual(version, bump.versions()[".claude-plugin/plugin.json"])

    def test_a_clean_tree_passes(self):
        self.assertEqual(bump.check(self.root)[0], [])

    def test_text_under_unreleased_is_refused(self):
        (self.root / "CHANGELOG.md").write_text(LOG.replace("## Unreleased\n\n", "## Unreleased\n\n- Hand-written.\n\n"), encoding="utf-8")
        problems = bump.check(self.root)[0]
        self.assertIn("changes/<branch>.md", problems[0])

    def test_a_second_changelog_under_skills_is_refused(self):
        extra = self.root / "skills" / "trustwright" / "CHANGELOG.md"
        extra.parent.mkdir(parents=True)
        extra.write_text("- C-1 appended by hand\n", encoding="utf-8")
        self.assertIn("skills/trustwright/CHANGELOG.md: there is one changelog", bump.check(self.root)[0][0])

    def test_a_malformed_change_file_is_refused(self):
        self.change("bad.md", "minor\n\n- No bump line.\n")
        self.assertIn("changes/bad.md", bump.check(self.root)[0][0])

    def test_disagreeing_copies_are_refused(self):
        second = ("VERSION.txt", bump.re.compile(r"^(v)([0-9.]+)($)", bump.re.M))
        self.addCleanup(setattr, bump, "COPIES", bump.COPIES)
        bump.COPIES = bump.COPIES + (second,)
        (self.root / "VERSION.txt").write_bytes(b"v0.24.1\n")
        self.assertIn("disagree", bump.check(self.root)[0][0])

    def test_release_takes_the_largest_bump_and_folds_every_file(self):
        self.change("a-fix.md", "bump: patch\n\n- A fix.\n")
        self.change("b-feature.md", "bump: minor\n\n- A feature.\n- Its second line.\n")
        self.change("README.md", "# not a change\n")
        self.assertEqual(bump.release(self.root, today="2026-12-06"), "0.25.0")
        self.assertEqual(set(bump.versions(self.root).values()), {"0.25.0"})
        log = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## Unreleased\n\n## 0.25.0 (2026-12-06)\n- A fix.\n- A feature.\n- Its second line.\n\n## 0.24.2", log)
        self.assertEqual(sorted(p.name for p in (self.root / "changes").iterdir()), ["README.md"])
        self.assertEqual(bump.check(self.root)[0], [])
        self.assertEqual(bump.notes("0.25.0", self.root), "- A fix.\n- A feature.\n- Its second line.")

    def test_nothing_waiting_releases_nothing(self):
        self.assertIsNone(bump.release(self.root))
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"), LOG)

    def test_a_major_bump_resets_minor_and_patch(self):
        self.change("x.md", "bump: major\n\n- Breaks the old way.\n")
        self.assertEqual(bump.release(self.root, today="2026-12-06"), "1.0.0")

    def test_windows_line_endings_are_kept(self):
        path = self.root / "CHANGELOG.md"
        path.write_bytes(LOG.replace("\n", "\r\n").encode("utf-8"))
        self.change("x.md", "bump: patch\r\n\r\n- A fix.\r\n")
        bump.release(self.root, today="2026-12-06")
        raw = path.read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))
        self.assertIn(b"## 0.24.3 (2026-12-06)\r\n- A fix.\r\n", raw)

    def test_the_cli_check_runs(self):
        done = subprocess.run([sys.executable, str(REPO / "scripts" / "bump.py")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("versions agree", done.stdout)


if __name__ == "__main__":
    unittest.main()
