"""Set each file's mtime to the time of the last commit that touched it (stdlib only).

    python3 .github/scripts/restore_mtimes.py <repo dir> <path inside it>

A fresh checkout stamps every file with the checkout time, but the export reports each cache's
date from its mtime (status.json `source_dates`), and the staleness alert reads those dates.
"""
from __future__ import annotations

import os
import subprocess
import sys


def main(repo: str, path: str) -> None:
    log = subprocess.run(
        ["git", "-C", repo, "log", "--no-renames", "--format=%x00%ct", "--name-only", "--", path],
        check=True, capture_output=True, text=True).stdout
    seen: set[str] = set()
    when = 0
    for line in log.splitlines():
        if line.startswith("\0"):
            when = int(line[1:])
        elif line and line not in seen:
            seen.add(line)                      # newest commit comes first
            f = os.path.join(repo, line)
            if os.path.isfile(f):
                os.utime(f, (when, when))
    print(f"restored dates on {len(seen)} files under {path}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
