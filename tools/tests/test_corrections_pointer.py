"""Until the corrections list is published, a page must not send the reader
there for a detail it does not hold."""

import re

from config import config
from tools import build_site as bs


def test_no_state_page_points_at_the_empty_corrections_list():
    corrections = (config.CONTENT_DIR / "pages" / "corrections.md").read_text(encoding="utf-8")
    if re.search(r"^approved: true", corrections, re.M):
        return
    for path in config.CONTENT_DIR.joinpath("states").glob("*.yaml"):
        cs = bs.load_yaml(path)
        for entry in (cs.get("position_codings") or []) + (cs.get("shift_events") or []):
            assert "corrections page" not in " ".join(str(entry.get("rationale") or "").split()), path.name
