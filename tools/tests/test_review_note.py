"""A review_note tells the reader that a newer document is being weighed. It is
claim-bearing: gated by its own approval, dash-free, and linked."""

import copy
import re

from config import config
from tools import build_site as bs
from tools import dossier_render as dr
from tools import validate_content as vc

USA = bs.load_yaml(config.CONTENT_DIR / "states" / "USA.yaml")
CODING = next(c for c in USA["position_codings"] if c.get("review_note"))


def _errors(note):
    errors = vc.Errors()
    vc._check_review_note(errors, "USA", {"review_note": note})
    return errors.items


def test_the_committed_note_is_valid():
    assert _errors(CODING["review_note"]) == []


def test_a_note_without_approval_link_or_with_a_dash_fails():
    for change in ({"approved": None}, {"url": ""}, {"text": "New paper \u2014 under review"}):
        assert _errors({**CODING["review_note"], **change}), change


def test_deploy_renders_the_note_only_when_approved():
    cs = copy.deepcopy(USA)
    note = next(c for c in cs["position_codings"] if c.get("review_note"))["review_note"]
    note["approved"] = False
    assert dr.review_note(cs, preview=False) == ""
    assert "DRAFT" in dr.review_note(cs, preview=True)
    note["approved"] = True
    assert "under review" in dr.review_note(cs, preview=False)


def test_the_note_never_changes_the_reading():
    assert CODING["code"] == "CCW-ONLY" and CODING["confidence"] == "EXPLICIT"


def test_no_state_page_points_at_the_empty_corrections_list():
    """Until the corrections list is published, a page must not send the
    reader there for a detail it does not hold."""
    corrections = (config.CONTENT_DIR / "pages" / "corrections.md").read_text(encoding="utf-8")
    if re.search(r"^approved: true", corrections, re.M):
        return
    for path in config.CONTENT_DIR.joinpath("states").glob("*.yaml"):
        cs = bs.load_yaml(path)
        for entry in (cs.get("position_codings") or []) + (cs.get("shift_events") or []):
            assert "corrections page" not in " ".join(str(entry.get("rationale") or "").split()), path.name
