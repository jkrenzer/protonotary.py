"""Pre-commit check that arch/protonotary.lock is not stale (hook `records-lock`).

`protonotary build --check --strict` alone passes against a lock written by the same stale
install: an editable install keeps the version it was installed with, so after a release tag it
still reports the old release, while CI builds the next one and finds the lock's `renderer`
stale. So first compare the installed release with the one git leads to, then check the records.
"""

import subprocess
import sys

from protonotary.codeload import release_version
from protonotary.hashing import installed_version


def main() -> int:
    """0 when the install is current and the records are up to date, else 1 or the check's
    exit code."""
    wanted = subprocess.run(
        ["poetry", "version", "-s"], check=True, capture_output=True, text=True
    ).stdout.strip()
    installed = installed_version()
    if release_version(wanted) != release_version(installed):
        print(
            f"records-lock: protonotary is installed as {installed}, but this commit builds "
            f"{wanted}; run `poetry install --only-root`, then `protonotary build`."
        )
        return 1
    check = subprocess.run(
        ["protonotary", "build", "--check", "--strict"],
        check=False,
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        stale = [
            line
            for line in check.stdout.splitlines()
            if not line.startswith("unchanged")
        ]
        print("\n".join(stale + [check.stderr.strip()]).strip())
        print(
            f"records-lock: `protonotary build --check --strict` exited {check.returncode}; "
            "run `protonotary build` and stage arch/."
        )
    return check.returncode


if __name__ == "__main__":
    sys.exit(main())
