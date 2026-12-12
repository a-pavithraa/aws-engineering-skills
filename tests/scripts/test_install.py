import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INSTALL = REPO / "install.py"
SKILLS = sorted(p.parent.name for p in (REPO / "skills").glob("*/SKILL.md"))


class CodexInstallTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="codex-home-"))
        self.env = {**os.environ, "CODEX_HOME": str(self.home)}

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def install(self):
        return subprocess.run([sys.executable, str(INSTALL), "--codex"], capture_output=True, text=True, env=self.env)

    def test_copies_every_skill(self):
        result = self.install()

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(SKILLS, sorted(p.name for p in (self.home / "skills").iterdir()))
        self.assertTrue((self.home / "skills" / "aws-iac-team-harness" / "scripts" / "check.py").is_file())

    def test_a_copy_reports_the_revision_it_was_copied_from(self):
        self.install()
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        scripts = self.home / "skills" / "creating-aws-projects" / "scripts"

        reported = subprocess.run([sys.executable, "-c", "import render; print(render.template_revision())"],
                                  cwd=scripts, capture_output=True, text=True)

        self.assertEqual(0, reported.returncode, reported.stderr)
        self.assertTrue(reported.stdout.strip().startswith(head), reported.stdout)
        self.assertTrue(reported.stdout.strip().endswith("+copied"), reported.stdout)

    def test_rerun_replaces_its_own_copies(self):
        self.install()
        stale = self.home / "skills" / "terraform-aws" / "stale.md"
        stale.write_text("old", encoding="utf-8")

        self.install()

        self.assertFalse(stale.exists())

    def test_keeps_a_folder_it_did_not_install(self):
        mine = self.home / "skills" / "terraform-aws"
        mine.mkdir(parents=True)
        (mine / "SKILL.md").write_text("my own", encoding="utf-8")

        result = self.install()

        self.assertEqual("my own", (mine / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("kept", result.stdout)

    def test_removes_its_copy_of_a_skill_no_longer_listed(self):
        self.install()
        renamed = self.home / "skills" / "aws-serverless"
        shutil.copytree(self.home / "skills" / "terraform-aws", renamed)
        other = self.home / "skills" / "someone-elses-skill"
        other.mkdir()

        result = self.install()

        self.assertFalse(renamed.exists())
        self.assertTrue(other.is_dir())
        self.assertIn("removed  aws-serverless", result.stdout)


FAKE_CLAUDE = """import os, sys
args = sys.argv[1:]
if args[:3] == ["plugin", "marketplace", "list"]:
    print("aws-serverless-skill")
elif args[:3] == ["plugin", "marketplace", "update"] and os.environ.get("FAKE_FAIL") == "update":
    sys.exit("network unreachable")
elif args[:2] == ["plugin", "install"] and os.environ.get("FAKE_FAIL") == "install":
    sys.exit("plugin not found")
"""


class ClaudeInstallTest(unittest.TestCase):
    """A fake claude on PATH: an install that failed must not exit 0."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="claude-fake-"))
        (self.tmp / "fake_claude.py").write_text(FAKE_CLAUDE, encoding="utf-8")
        (self.tmp / "claude.cmd").write_text(f'@"{sys.executable}" "%~dp0fake_claude.py" %*\n', encoding="utf-8")
        launcher = self.tmp / "claude"
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fake_claude.py" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
        self.env = {**os.environ, "PATH": str(self.tmp) + os.pathsep + os.environ.get("PATH", ""),
                    "CLAUDE_CONFIG_DIR": str(self.tmp / "config")}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, fail=""):
        return subprocess.run([sys.executable, str(INSTALL)], capture_output=True, text=True,
                              env={**self.env, "FAKE_FAIL": fail})

    def test_a_clean_install_exits_zero(self):
        result = self.install()

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("updated  marketplace", result.stdout)

    def test_a_failed_marketplace_update_exits_nonzero_with_its_message(self):
        result = self.install("update")

        self.assertEqual(1, result.returncode, result.stdout)
        self.assertIn("FAILED   marketplace update aws-serverless-skill: network unreachable", result.stdout)

    def test_a_failed_plugin_install_exits_nonzero_with_its_message(self):
        result = self.install("install")

        self.assertEqual(1, result.returncode, result.stdout)
        self.assertIn("plugin not found", result.stdout)


if __name__ == "__main__":
    unittest.main()
