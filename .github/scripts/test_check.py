# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Black-box regressions for the dependency-free syntax checker."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path


FORMATS = (
    (".py", "value = 1\n", "def unfinished(\n", "SyntaxError"),
    (".json", "{}\n", "{invalid\n", "JSONDecodeError"),
    (".sh", "echo valid\n", "if then\n", "syntax error"),
)


class SyntaxCheckerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checker = self.root / ".github/scripts/check.py"
        self.checker.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name("check.py"), self.checker)
        (self.root / "benchmark_tools").mkdir()
        self.git("init", "-q")
        self.git("add", ".github/scripts/check.py")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    @contextmanager
    def source(self, name, contents, tracked=True):
        path = self.root / "benchmark_tools" / name
        path.write_text(contents)
        if tracked:
            self.git("add", "--", str(path.relative_to(self.root)))
        try:
            yield path
        finally:
            path.unlink(missing_ok=True)

    def check(self, *args):
        return subprocess.run(
            [sys.executable, "-I", "-S", str(self.checker), *args],
            cwd=self.root,
            env={**os.environ, "LC_ALL": "C"},
            text=True,
            errors="backslashreplace",
            capture_output=True,
        )

    def test_suffix_only_names_match_standalone_checks(self):
        for suffix, valid, invalid, error in FORMATS:
            with self.subTest(suffix=suffix), self.source(suffix, valid) as path:
                result = self.check("--tracked")
                self.assertEqual(result.returncode, 0, result.stderr)
                path.write_text(invalid)
                for args in ((), ("--tracked",)):
                    result = self.check(*args)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn(error, result.stderr)

    def test_deleted_files_are_skipped_but_broken_symlinks_fail(self):
        for suffix, valid, _, _ in FORMATS:
            with self.subTest(suffix=suffix), self.source("deleted source" + suffix, valid) as path:
                path.unlink()
                result = self.check("--tracked")
                self.assertEqual(result.returncode, 0, result.stderr)
                path.symlink_to("missing-target")
                result = self.check("--tracked")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(path.name, result.stderr)

    def test_invalid_tracked_sources_fail(self):
        for suffix, _, invalid, error in FORMATS:
            with self.subTest(suffix=suffix), self.source("tracked source" + suffix, invalid):
                result = self.check("--tracked")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(error, result.stderr)

    def test_untracked_and_ignored_drafts_are_excluded(self):
        (self.root / ".git/info/exclude").write_text("ignored draft.py\n")
        for name in ("untracked draft.py", "ignored draft.py"):
            with self.subTest(name=name), self.source(name, "def unfinished(\n", tracked=False) as path:
                result = self.check("--tracked")
                self.assertEqual(result.returncode, 0, result.stderr)
                result = self.check()
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(path.name, result.stderr)


if __name__ == "__main__":
    unittest.main()
