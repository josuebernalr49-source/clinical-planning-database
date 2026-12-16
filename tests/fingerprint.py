"""A short hash of every generated table, to prove that a seed always builds the same rows.

After a change of the generator, ``python tests/fingerprint.py`` stores them again.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

STORED = Path(__file__).with_name("fingerprints.json")


def fingerprints(tables: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Hash of the rows of each table (``settings`` carries the version, so it is left out)."""
    return {
        name: hashlib.sha256(
            frame.to_csv(index=False, lineterminator="\n").encode("utf-8")
        ).hexdigest()[:16]
        for name, frame in tables.items()
        if name != "settings"
    }


def stored() -> dict[str, str]:
    """The fingerprints of the small network that the tests build."""
    return json.loads(STORED.read_text(encoding="utf-8"))


if __name__ == "__main__":
    from conftest import SMALL

    from planning_db.database import generate_tables

    text = json.dumps(fingerprints(generate_tables(SMALL)), indent=2) + "\n"
    STORED.write_text(text, encoding="utf-8", newline="\n")
    print(STORED)
