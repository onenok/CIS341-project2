"""Rebuild the submission notebook from the development notebook.

Usage
-----
    python tools/sync_submission.py

The submission copy is regenerated, never edited in place: it gets a banner cell
and keeps whatever outputs the development notebook had. Clear the development
notebook's outputs before committing it.
"""

from __future__ import annotations

import copy
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "notebooks" / "gallery_dev.ipynb"
SUB = ROOT / "submission" / "CIS341_Group06_Project_Gallery.ipynb"

BANNER = """\
> **繳交檔**。由 `notebooks/gallery_dev.ipynb` 重新產生（`tools/sync_submission.py`），
> 請勿直接編輯本檔；修改請改開發檔後重新同步並重跑。
"""


def main() -> None:
    """Copy the development notebook to the submission path and add the banner."""
    nb = json.loads(DEV.read_text(encoding="utf-8"))
    out = copy.deepcopy(nb)

    banner = None
    if SUB.exists():
        existing = json.loads(SUB.read_text(encoding="utf-8"))["cells"][:1]
        if existing and "繳交檔" in "".join(existing[0]["source"]):
            banner = existing[0]

    if banner is None:
        banner = {
            "cell_type": "markdown",
            "id": uuid.uuid4().hex[:8],
            "metadata": {},
            "source": BANNER.splitlines(keepends=True),
        }
    out["cells"].insert(0, banner)

    SUB.parent.mkdir(parents=True, exist_ok=True)
    SUB.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{DEV.name} ({len(nb['cells'])} cells) -> {SUB.relative_to(ROOT)} ({len(out['cells'])} cells)")


if __name__ == "__main__":
    main()