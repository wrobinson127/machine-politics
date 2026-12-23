"""A resolution waiting for its roll call is recorded as waiting: it never
reaches the vote data, and it never passes for a complete record."""

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs


def _pending():
    path = config.CONTENT_DIR / "votes_pending.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["pending"]


def test_pending_resolutions_are_not_in_the_vote_data():
    votes = bs.load_votes()
    for p in _pending():
        assert p["key"] not in config.LAWS_RESOLUTIONS
        assert p["key"] not in votes["resolutions"]


def test_named_votes_match_the_tally_and_real_states():
    states = bs.load_votes()["states"]
    for p in _pending():
        named = p["named_votes"]
        assert len(named["N"]) == p["tally"]["no"]
        assert len(named["A"]) == p["tally"]["abstain"]
        assert not set(named["N"]) & set(named["A"])
        assert set(named["N"]) | set(named["A"]) <= set(states)
        assert set(p["cosponsors_as_tabled"]["members"]) <= set(states)
        assert sum(p["tally"].values()) <= 193
        # Yes votes and absences are only known once the roll call is read.
        assert set(named) == {"N", "A"} and p["roll_call"] == "not_read"
        assert p["retrieved"] and p["tally_source"] and p["named_votes_source"]
