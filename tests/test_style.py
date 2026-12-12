import unittest
from pathlib import Path

STYLE = Path(__file__).resolve().parent.parent / "output-styles" / "evidence.md"


class Style(unittest.TestCase):
    def setUp(self):
        text = STYLE.read_text(encoding="utf-8")
        _, head, self.body = text.split("---\n", 2)
        self.head = dict(line.split(": ", 1) for line in head.strip().splitlines())

    def test_frontmatter(self):
        self.assertEqual(self.head["name"], "Evidence")
        self.assertTrue(self.head["description"])
        # Without this a custom style drops Claude Code's coding instructions.
        self.assertEqual(self.head["keep-coding-instructions"], "true")
        # The style is the person's choice: it must not override their own setting.
        self.assertNotIn("force-for-plugin", self.head)

    def test_the_three_lines_and_when_each_is_shown(self):
        for label in ("**Confidence:**", "**Verified:**", "**Unverified:**"):
            self.assertIn(label, self.body)
        self.assertIn("only when confidence is Medium or Low", self.body)
        self.assertIn("Always show this line", self.body)
        self.assertIn('Do not write "Unverified: none"', self.body)
        self.assertNotIn("**Confidence:** High", self.body)


if __name__ == "__main__":
    unittest.main()
