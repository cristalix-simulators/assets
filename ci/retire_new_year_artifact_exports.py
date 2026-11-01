"""Emit exact SFTP removals for the retired standalone relic exports in dev."""

import os
import re
import sys
from pathlib import Path, PurePosixPath


COLLECTIONS = (
    "01_frost", "02_amber", "03_moss", "04_crimson", "05_moon",
    "06_storm", "07_tide", "08_sun", "09_pine", "10_comet",
)
KINDS = ("clock", "crown", "flower", "goblet")
VARIANTS = ("icons/64", "icons/128", "textures")


def commands(remote_base):
    base = PurePosixPath(remote_base)
    if (
        not re.fullmatch(r"/?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", remote_base)
        or ".." in base.parts
        or base.name != "dev"
        or len(base.parts) < 2
    ):
        raise ValueError("Expected the explicit dev storage path")

    target = base / "new-year/artifacts"
    paths = [target / "README.md", target / "catalog.json"]
    paths.extend(
        target / variant / f"{collection}_{kind}.png"
        for variant in VARIANTS
        for collection in COLLECTIONS
        for kind in KINDS
    )
    # Missing files are expected when a deployment is retried.
    result = [f'-rm "{path}"' for path in paths]
    # rmdir only removes empty directories; it cannot remove unknown contents.
    result.extend(
        f'-rmdir "{target / relative}"'
        for relative in ("icons/64", "icons/128", "textures", "icons", ".")
    )
    return result


if __name__ == "__main__":
    if os.environ.get("CI_COMMIT_BRANCH") != "dev":
        raise SystemExit("Relic export retirement is restricted to dev")
    source = Path(os.environ.get("STORAGE_SOURCE_DIR", "storage")) / "new-year/artifacts"
    if not source.exists():
        print("\n".join(commands(sys.argv[1])))
