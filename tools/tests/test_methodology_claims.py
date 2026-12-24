"""The methodology page says whose statements have been read and which sources
have an archived copy. Both were once typed by hand and went wrong. These hold
the built page to the state pages and to the validator's own warnings."""

import html
import re

from config import config
from tools import build_site as bs
from tools import validate_content as vc


def _methodology():
    raw = (config.SITE_DIR / "methodology.html").read_text(encoding="utf-8")
    return html.unescape(re.sub(r"<[^>]+>", "", raw))


def test_statements_claim_matches_the_state_pages():
    para = next(p for p in _methodology().splitlines() if p.startswith("Statements:"))
    _, _, states = bs.load_content()
    pages = {cs["display_name"]: " ".join(
        (config.SITE_DIR / "state" / f"{iso3}.html").read_text(encoding="utf-8").split())
        for iso3, cs in states.items()}
    none = [n for n, p in pages.items() if "This site has not yet reviewed this country's statements" in p]
    unread = [n for n, p in pages.items() if "this site has not yet reviewed them" in p]
    own_voice = [n for n, p in pages.items() if "does not rest on a separate statement in" in p]
    assert f"finding for {193 - len(none)} of the 193" in para
    for name in none + unread + own_voice:
        assert name in para, f"{name}'s page states a gap the methodology page leaves out"


def test_archive_claim_matches_the_validator():
    # an unapproved record is not on the site, so the page does not count it
    drafts = [r["instrument_id"] for r in bs.load_sponsorships() if not bs.is_approved(r)]
    gaps = [w for w in vc.validate().warnings if "no archived snapshot" in str(w)
            and not any(d in str(w) for d in drafts)]
    text = _methodology()
    if gaps:
        assert f"except {len(gaps)} with no archived copy yet" in text
    else:
        assert "both its live link and an archived copy" in text


def test_no_gap_reads_as_no_gap():
    ok = {"approved": True, "name": "x", "list_source_archived": "u", "archived": "u"}
    assert "except" not in bs.archived_copies_sentence({}, [ok], [ok])
    own = {"display_name": "A", "position_codings": [
        {"approved": True, "rationale": "r", "evidence": [{"source": "s"}]}]}
    said = bs.statements_read_sentence({"AAA": own}, {"s": {"type": "statement"}})
    assert said == "this site has published a finding for 1 of the 1 member states."
