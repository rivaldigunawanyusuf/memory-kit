"""python3 -m unittest discover tests"""
import http.client
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills/memory-kit/scripts"
sys.path.insert(0, str(SCRIPTS))
import memory  # noqa: E402

GOOD = """---
project: Shop
status: active
updated: {date}
---

# Memory: Shop

## Summary

A shop.

## Now

- Nothing open.

## Rules

- Ask before changing prices.

## Read when needed

| When working on | Read |
| --- | --- |
| Refunds | [refunds](memory/refunds.md) |
"""


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "Projects/shop"
        (self.root / ".git").mkdir(parents=True)

    def write(self, path, text):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def good(self):
        self.write(".ai/MEMORY.md", GOOD.format(date=memory.today()))
        self.write(".ai/memory/refunds.md", "# Refunds\n\n- Two people approve.\n")

    def codes(self):
        fix, review = memory.check(self.root)
        return [c for c, _ in fix], [c for c, _ in review]

    def run_script(self, *args, cwd=None):
        env = {**os.environ, "MEMORY_KIT_HOME": str(self.home)}
        return subprocess.run([sys.executable, SCRIPTS / "memory.py", *map(str, args)], env=env, cwd=cwd or self.home, capture_output=True, text=True)


class Check(Case):
    def test_good_memory_passes(self):
        self.good()
        self.assertEqual(self.codes(), ([], []))

    def test_missing(self):
        self.assertEqual(self.codes(), (["missing"], []))

    def test_every_problem_is_named(self):
        self.good()
        text = GOOD.format(date="2020-01-01")
        for change, code in [
            (text.replace("project: Shop\n", ""), "no-field"),
            (text.replace("status: active", "status: maybe"), "bad-status"),
            (text.replace("2020-01-01", "yesterday"), "bad-date"),
            (text.replace("## Rules", "## Laws"), "no-section"),
            (text.replace("## Summary", "## X").replace("## Now", "## Summary").replace("## X", "## Now"), "order"),
            (text + "\n" * 61, "too-big"),
            (text.replace("memory/refunds.md", "memory/none.md"), "broken-link"),
            (text.replace("| Refunds | [refunds](memory/refunds.md) |\n", ""), "not-in-index"),
            (text + "\npassword: hunter2hunter2\n", "secret"),
        ]:
            with self.subTest(code):
                self.write(".ai/MEMORY.md", change)
                self.assertIn(code, self.codes()[0])

    def test_old_and_gone_are_for_review(self):
        self.good()
        self.write(".ai/MEMORY.md", GOOD.format(date="2020-01-01"))
        self.write(".ai/memory/refunds.md", "# Refunds\n\n- See `src/gone.py` and `src/here.py`.\n")
        self.write("api/src/here.py", "")
        self.assertEqual(memory.check(self.root), ([], [("old", "2020-01-01"), ("gone", "refunds.md: src/gone.py")]))

    def test_places_of_secrets_are_not_secrets(self):
        for text in ["The token is in the password manager.", "password: `$DB_PASSWORD`", "postgres://user:<password>@host/db", "api_key: see .env"]:
            self.assertIsNone(memory.SECRETS.search(text), text)


class Files(Case):
    def test_new_passes_check_in_both_languages_and_never_overwrites(self):
        for lang in memory.SECTIONS:
            with self.subTest(lang):
                root = self.home / "Projects" / lang
                (root / ".git/info").mkdir(parents=True)
                self.assertTrue(memory.new(root, lang, False))
                self.assertEqual(memory.check(root)[0], [])
                self.assertIn(".ai/", (root / ".git/info/exclude").read_text())
                (root / ".ai/MEMORY.md").write_text("mine")
                self.assertFalse(memory.new(root, lang, False))
                self.assertEqual((root / ".ai/MEMORY.md").read_text(), "mine")
                self.assertEqual((root / ".git/info/exclude").read_text().count(".ai/"), 1)

    def test_archive_keeps_every_copy(self):
        self.good()
        first, second = memory.archive_project(self.root), memory.archive_project(self.root)
        self.assertEqual((first[0], second[0]), (2, 2))
        self.assertNotEqual(first[1], second[1])
        self.assertEqual((second[1] / "memory/refunds.md").read_text(), "# Refunds\n\n- Two people approve.\n")

    def test_a_folder_can_keep_its_own_archive(self):
        self.good()
        (self.home / ".config/memory-kit").mkdir(parents=True)
        (self.home / ".config/memory-kit/config.json").write_text('{"folders": {"shop": {"archive": "inside"}}}')
        self.assertEqual(self.run_script("archive").returncode, 0)
        self.assertTrue((self.root / ".ai/archive" / memory.today() / "MEMORY.md").is_file())
        self.assertFalse((self.home / ".local/share/memory-kit/archive").exists())

    def test_index_is_found_from_a_subfolder_and_silent_elsewhere(self):
        self.good()
        (self.root / "src/deep").mkdir(parents=True)
        out = self.run_script("index", cwd=self.root / "src/deep").stdout
        self.assertIn("Ask before changing prices", out)
        self.assertNotIn("updated:", out)
        self.assertEqual(self.run_script("index").stdout.strip(), "")
        self.assertIn("# Project memory", self.run_script("index", "--rule").stdout)


    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs file permissions")
    def test_settings_that_cannot_be_read(self):
        self.good()
        settings = self.home / ".config/memory-kit"
        settings.mkdir(parents=True)
        settings.chmod(0)
        self.addCleanup(settings.chmod, 0o700)
        self.assertEqual(self.run_script("check", self.root).returncode, 0)
        self.assertEqual(self.run_script("new", self.root).returncode, 0)
        everything = self.run_script("archive")
        self.assertIn("Cannot read", everything.stderr)
        self.assertFalse((self.home / ".local").exists())

    def test_short_paths(self):
        self.assertEqual(memory.short(memory.HOME / "a/b"), "~/a/b")
        self.assertEqual(memory.short(Path("/x") / str(memory.HOME)[1:] / "b"), "/x" + str(memory.HOME) + "/b")


class Reader(Case):
    def test_only_this_computer_with_the_key_gets_in(self):
        self.good()
        port = 47691
        env = {**os.environ, "MEMORY_KIT_HOME": str(self.home), "MEMORY_KIT_PORT": str(port)}
        server = subprocess.Popen([sys.executable, SCRIPTS / "reader.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)

        def status(path, method="GET", **headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request(method, path, headers=headers)
            r = c.getresponse()
            answer = r.status, r.read().decode(errors="replace")
            c.close()
            return answer

        for _ in range(50):
            try:
                page = status("/")
                break
            except OSError:
                time.sleep(.1)
        self.assertEqual(page[0], 200)
        self.assertEqual(status("/api/all")[0], 403)
        self.assertEqual(status("/api/archive-all", "POST")[0], 403)
        self.assertEqual(status("/", Host="evil.example")[0], 403)
        for path in ("/../../../etc/passwd", "/lib/../../scripts/memory.py", "/lib/%2e%2e/%2e%2e/scripts/memory.py"):
            self.assertIn(status(path)[0], (403, 404), path)
        key = re.search(r"window\.KEY = '([^']+)'", page[1]).group(1)
        code, body = status("/api/all", **{"X-Key": key})
        self.assertEqual(code, 200)
        self.assertIn("Shop", body)


if __name__ == "__main__":
    unittest.main()
