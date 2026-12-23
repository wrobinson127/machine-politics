"""A resolution waiting for its roll call is recorded as waiting: it never
reaches the vote data, and it never passes for a complete record."""

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs


SAMPLE = Path(__file__).parent / "fixtures" / "votes_pending_sample.yaml"


def _pending(path=SAMPLE):
    """81/59 as it was recorded while its roll call was missing."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))["pending"]


def test_pending_resolutions_are_not_in_the_vote_data():
    votes = bs.load_votes()
    for p in _pending(config.CONTENT_DIR / "votes_pending.yaml"):
        assert p["key"] not in config.LAWS_RESOLUTIONS
        assert p["key"] not in votes["resolutions"]


def test_named_votes_match_the_tally_and_real_states():
    states = bs.load_votes()["states"]
    for p in _pending() + _pending(config.CONTENT_DIR / "votes_pending.yaml"):
        named = p["named_votes"]
        assert len(named["N"]) == p["tally"]["no"]
        assert len(named["A"]) == p["tally"]["abstain"]
        assert not set(named["N"]) & set(named["A"])
        assert set(named["N"]) | set(named["A"]) <= set(states)
        assert sum(p["tally"].values()) <= 193
        # Yes votes and absences are only known once the roll call is read.
        assert set(named) == {"N", "A"} and p["roll_call"] == "not_read"
        assert p["retrieved"] and p["tally_source"] and p["named_votes_source"]


def test_state_pages_show_only_what_is_on_record():
    """A named state shows its vote; an unnamed one says its vote is not on
    record, and nothing on its page reads as a Yes or as not voting."""
    from tools import dossier_render as dr
    p = {**_pending()[0], "approved": True}
    for iso3, said in (("RUS", "voted against."), ("POL", "abstained.")):
        assert said in dr.later_votes(iso3, "Name", [p], preview=False)
    unnamed = dr.later_votes("BRA", "Brazil", [p], preview=False)
    assert "This site does not have this state's vote on this resolution yet" in unnamed
    assert "Brazil" not in unnamed and "did not vote" not in unnamed
    assert dr.later_votes("RUS", "Name", [{**p, "approved": False}], preview=False) == ""


def test_votes_page_states_the_gap(monkeypatch):
    votes, states = bs.load_votes(), bs.load_content()[2]
    p = {**_pending()[0], "approved": True}
    html = bs.pending_vote_section(p, votes, states, None, False)
    assert "leaves out 11 of the 193 member states, and it doesn't say which" in html
    assert "Non-voting" not in html and "not an official record" in html
    assert "137 states voted in favor, 5 against and 15 abstained" in html


def test_resolution_81_59_left_the_pending_list():
    """With the roll call read, no page says a vote on it is missing."""
    votes_html = (config.SITE_DIR / "votes.html").read_text(encoding="utf-8")
    assert "137 states voted in favor, 5 against and 15 abstained" in votes_html
    for page in [config.SITE_DIR / "votes.html", *(config.SITE_DIR / "state").glob("*.html")]:
        html = page.read_text(encoding="utf-8")
        for gap in ("does not have this state's vote", "does not have its vote",
                    "does not have these names", "does not have every state's vote"):
            assert gap not in html, page.name
