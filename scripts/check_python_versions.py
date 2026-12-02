"""Check that the CI test matrix and pyproject.toml cover LATEST_PYTHON.

Renovate bumps LATEST_PYTHON in .github/workflows/build.yml but cannot extend the
test matrix or the pyproject.toml metadata, so this check fails until they are updated.
"""

import json
import os
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "build.yml"
PYPROJECT = ROOT / "pyproject.toml"


def main() -> int:
    latest = os.environ["LATEST_PYTHON"]
    problems: list[str] = []

    match = re.search(r"^\s*python-version:\s*(\[.*\])", WORKFLOW.read_text("utf-8"), re.M)
    if not match:
        problems.append(f"Could not find the python-version matrix in {WORKFLOW.name}.")
    else:
        matrix = json.loads(match.group(1))
        if matrix[-1] != latest:
            problems.append(
                f"The last element of the python-version matrix in {WORKFLOW.name} is "
                f"{matrix[-1]!r}, but LATEST_PYTHON is {latest!r}."
            )

    project = tomllib.loads(PYPROJECT.read_text("utf-8"))["project"]
    classifier = f"Programming Language :: Python :: {latest}"
    if classifier not in project["classifiers"]:
        problems.append(f"pyproject.toml is missing the classifier {classifier!r}.")

    upper = re.search(r"<\s*(\d+)\.(\d+)", project["requires-python"])
    if upper:
        major, minor = map(int, latest.split("."))
        if (major, minor) >= (int(upper.group(1)), int(upper.group(2))):
            problems.append(
                f"requires-python ({project['requires-python']!r}) in pyproject.toml "
                f"excludes {latest}."
            )

    if problems:
        for problem in problems:
            print(f"::error::{problem}")
        print(
            f"\nLATEST_PYTHON was changed to {latest}. To fix this build, update BOTH:\n"
            f"  1. the python-version matrix array in .github/workflows/{WORKFLOW.name} "
            f"(add {latest!r} as the LAST element), and\n"
            "  2. the 'Programming Language :: Python' classifiers (and requires-python "
            "if needed) in pyproject.toml.",
            file=sys.stderr,
        )
        return 1

    print(f"OK: matrix and pyproject.toml cover Python {latest}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
