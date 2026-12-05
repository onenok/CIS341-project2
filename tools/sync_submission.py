"""Rebuild the submission notebook from the development notebook.

Usage
-----
    python tools/sync_submission.py

The submission copy is regenerated, never edited in place: it is a plain copy of
the development notebook, outputs included, so the contribution table stays the
first cell. Clear the development notebook's outputs before committing it.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "notebooks" / "gallery_dev.ipynb"
SUB = ROOT / "submission" / "CIS341_Group06_Project_Gallery.ipynb"


def main() -> None:
    """Copy the development notebook to the submission path."""
    nb = json.loads(DEV.read_text(encoding="utf-8"))
    out = copy.deepcopy(nb)

    SUB.parent.mkdir(parents=True, exist_ok=True)
    SUB.write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    counts = f"{len(nb['cells'])} cells -> {len(out['cells'])} cells"
    print(f"{DEV.name} ({counts}) -> {SUB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()