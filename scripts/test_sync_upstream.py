"""Regression checks for upstream merge policy; no application builds."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync_upstream as sync


class SyncPolicyTests(unittest.TestCase):
    def test_import_whitespace_and_preserve_fork(self):
        self.exercise()

    def test_conflicting_source_edit_aborts_without_commit(self):
        self.exercise(fork_edit="source.cs")

    def test_independent_source_edit_aborts_without_commit(self):
        self.exercise(fork_edit="fork-only.cs")

    def exercise(self, fork_edit=None):
        scratch = Path(__file__).resolve().parents[1] / ".tmp"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="v2rayn-sync-test-", dir=scratch) as directory:
            root = Path(directory)

            def git(*args, check=True):
                return subprocess.run(
                    ["git", *args], cwd=root, check=check, capture_output=True
                )

            def put(path, content):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")

            git("init", "--initial-branch=master")
            git("config", "user.name", "Sync test")
            git("config", "user.email", "test@example.invalid")
            git("config", "core.autocrlf", "false")
            put("README.md", "base\n")
            put("source.cs", "base\n")
            put("package-debian-x86.sh", "\n".join(f"line {i}" for i in range(20)) + "\n")
            put("v2rayN/v2rayN.WebAPI/README.md", "upstream documentation\n")
            put("old-source.cs", "obsolete\n")
            git("add", ".")
            git("commit", "-m", "base")
            git("checkout", "-b", "upstream")
            put("README.md", "upstream\n")
            put("source.cs", "upstream with spaces   \n")
            put(".github/workflows/new.yml", "upstream workflow\n")
            (root / "scripts").mkdir()
            git("mv", "package-debian-x86.sh", "scripts/package-debian.sh")
            put("v2rayN/v2rayN.WebAPI/README.md", "new upstream documentation\n")
            git("rm", "old-source.cs")
            put("new-source.cs", "new upstream file\n")
            git("add", ".")
            git("commit", "-m", "upstream")
            git("checkout", "master")
            put("README.md", "Russian documentation\n")
            put("v2rayN/v2rayN.WebAPI/README.md", "fork documentation\n")
            git("rm", "package-debian-x86.sh")
            if fork_edit:
                put(fork_edit, "fork code\n")
            git("add", ".")
            git("commit", "-m", "fork")
            before = git("rev-parse", "HEAD").stdout
            native_git = sync.git

            def fetch_local(*args, **kwargs):
                if args[0] == "fetch":
                    (root / ".git" / "FETCH_HEAD").write_bytes(
                        git("rev-parse", "upstream").stdout
                    )
                    return subprocess.CompletedProcess(args, 0)
                return native_git(*args, **kwargs)

            with patch.object(sync, "ROOT", root), patch.object(sync, "git", fetch_local):
                result = sync.main()
                if not fork_edit:
                    self.assertEqual(sync.main(), 0)  # repeat is a no-op
            self.assertEqual(result, 1 if fork_edit else 0)
            self.assertEqual((root / "README.md").read_text(), "Russian documentation\n")
            self.assertFalse((root / ".github/workflows/new.yml").exists())
            self.assertFalse((root / "package-debian-x86.sh").exists())
            self.assertEqual((root / "v2rayN/v2rayN.WebAPI/README.md").read_text(),
                             "fork documentation\n")
            self.assertFalse(git("status", "--porcelain").stdout)
            if fork_edit:
                self.assertEqual(git("rev-parse", "HEAD").stdout, before)
                self.assertEqual((root / fork_edit).read_text(), "fork code\n")
            else:
                self.assertEqual((root / "source.cs").read_text(), "upstream with spaces   \n")
                self.assertTrue((root / "scripts/package-debian.sh").is_file())
                self.assertTrue((root / "new-source.cs").is_file())
                self.assertFalse((root / "old-source.cs").exists())
                self.assertEqual(len(git("rev-list", "--parents", "-n", "1", "HEAD").stdout.split()), 3)
                self.assertFalse(git("diff", "--name-only", "upstream", "HEAD",
                                     "--", *sync.SOURCE_PATHS).stdout)


if __name__ == "__main__":
    unittest.main()
