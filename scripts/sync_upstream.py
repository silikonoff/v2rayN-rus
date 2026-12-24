#!/usr/bin/env python3
"""Mirror upstream source while preserving the explicit fork overlay."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = (
    "README.md",
    "docs/ru",
    "v2rayN/v2rayN.WebAPI/README.md",
    ".github/workflows",
    "scripts/check_docs.py",
    "scripts/sync_upstream.py",
    "scripts/test_sync_upstream.py",
    "scripts/update_preview.py",
    "scripts/test_update_preview.py",
    "package-debian-x86.sh",
    "package-rhel-x86.sh",
)
SOURCE_PATHS = (".", *(f":(exclude){path}" for path in PROTECTED))


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, check=check)


def main() -> int:
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise RuntimeError("Working tree must be clean before upstream merge")
    git("fetch", "--no-tags", "https://github.com/2dust/v2rayN.git", "refs/heads/master")
    upstream = subprocess.check_output(
        ["git", "rev-parse", "FETCH_HEAD"], cwd=ROOT, text=True
    ).strip()
    bases = subprocess.check_output(
        ["git", "merge-base", "--all", "HEAD", upstream], cwd=ROOT, text=True
    ).split()
    if len(bases) != 1:
        raise RuntimeError("Expected one shared upstream ancestor")
    base = bases[0]

    # This fork carries documentation and CI changes only. Never replace
    # independent source edits or silently accept an incomplete older import.
    fork_changes = git("diff", "--quiet", base, "HEAD", "--", *SOURCE_PATHS, check=False)
    if fork_changes.returncode == 1:
        git("diff", "--name-status", "--no-renames", base, "HEAD", "--", *SOURCE_PATHS)
        print("Unexpected fork changes outside the protected paths; sync stopped", file=sys.stderr)
        return 1
    fork_changes.check_returncode()
    if base == upstream:
        print("Upstream is already incorporated")
        return 0

    # Record both parents, then replace the non-overlay tree with upstream's
    # exact snapshot. This avoids rename/delete conflicts across the overlay.
    try:
        git("merge", "--no-commit", "--no-ff", "-s", "ours", upstream)
        git("restore", f"--source={upstream}", "--staged", "--worktree", "--", *SOURCE_PATHS)
        git("diff", "--cached", "--exit-code", "--name-status", upstream, "--", *SOURCE_PATHS)
        git("diff", "--cached", "--exit-code", "--name-status", "HEAD", "--", *PROTECTED)
        git("commit", "-m", f"Sync upstream v2rayN {upstream[:12]}")
    except (RuntimeError, subprocess.CalledProcessError):
        git("merge", "--abort", check=False)
        raise
    print(f"Imported exact upstream source {upstream}; protected paths preserved")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Upstream sync failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
