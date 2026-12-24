"""NONE is a coverage statement, never a position (config invariant 6). Its
as_of is the date the record was reviewed, not a date a position began."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools import build_site as bs


def _none(as_of, confidence="INFERRED"):
    return {"code": "NONE", "as_of": as_of, "confidence": confidence,
            "approved": True}


def test_the_figures_carry_none_with_its_review_date():
    """The figures read one payload: NONE must reach it as a coverage code with its review date, so the tooltip can say
    "reviewed", never "since"."""
    votes = bs.load_votes()
    states = {"PRK": {"position_codings": [_none("2026-07-17")]}}
    rows = bs.viz.payload(votes, states, False, bs.current_position,
                          lambda i, e, c: i, bs.iso)
    (row,) = [r for r in rows if r["i"] == "PRK"]
    assert row["p"] == "NONE" and row["s"] == "2026-07-17"


def test_the_states_table_labels_none_as_no_stated_position():
    votes = bs.load_votes()
    states = {"PRK": {"position_codings": [_none("2026-07-17")]}}
    rows = bs.viz.payload(votes, states, False, bs.current_position,
                          lambda i, e, c: i, bs.iso)
    html = bs.states_table_html(rows, "", bs.VIZ_FALLBACK)
    prk = html[html.index('state/PRK.html'):]
    prk = prk[:prk.index("</tr>")]
    assert "No stated position" in prk and "Not yet reviewed" not in prk
    # The date is a review date, never a "since" for a position NONE is not.
    since = prk[prk.index('class="since quiet"'):]
    assert since.startswith('class="since quiet">reviewed 2026-07-17<'), since[:60]
