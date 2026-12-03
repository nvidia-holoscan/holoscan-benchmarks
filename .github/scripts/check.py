# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Check portable source and metadata syntax without runtime dependencies."""

import argparse
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIRS = ("benchmarks", "benchmark_tools", ".github/scripts")

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--tracked", action="store_true", help="Check only Git-tracked files")
args = parser.parse_args()

tracked_paths = None
if args.tracked:
    tracked_paths = [
        ROOT / os.fsdecode(path)
        for path in subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--", *SOURCE_DIRS], cwd=ROOT
        ).split(b"\0")
        if path
    ]


def source_files(suffix):
    if tracked_paths is not None:
        # Keep broken symlinks so validation still reports their missing targets.
        return sorted(
            path
            for path in tracked_paths
            if path.name.endswith(suffix) and os.path.lexists(path)
        )
    return [
        path
        for directory in SOURCE_DIRS
        for path in sorted((ROOT / directory).rglob(f"*{suffix}"))
    ]


python_files = source_files(".py")
for path in python_files:
    compile(path.read_bytes(), str(path), "exec")

json_files = source_files(".json")
for path in json_files:
    json.loads(path.read_text(encoding="utf-8"))

shell_files = source_files(".sh")
for path in shell_files:
    subprocess.run(["bash", "-n", str(path)], check=True)

print(
    f"Validated {len(python_files)} Python files, {len(json_files)} JSON files, "
    f"and {len(shell_files)} shell scripts."
)
