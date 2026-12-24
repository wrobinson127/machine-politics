"""A country with no stated position says where the site looked and names what
it has not read, and an observer sees the joint statement that it joined."""

import html
import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs

NOTES = yaml.safe_load((config.CONTENT_DIR / "search_notes.yaml").read_text(encoding="utf-8"))["countries"]


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    out = tmp_path_factory.mktemp("preview")
    bs.build(out, preview=True)
    return out


def _page(out, iso3):
    return html.unescape((out / "state" / f"{iso3}.html").read_text(encoding="utf-8"))


def test_every_note_and_every_unread_statement_is_on_its_page(preview):
    for iso3, note in NOTES.items():
        page = _page(preview, iso3)
        assert note["looked"] in page, iso3
        for e in note.get("not_read") or []:
            assert e["text"] in page, (iso3, e["text"])


def test_no_page_says_a_country_was_reviewed_and_found_silent(preview):
    for iso3 in NOTES:
        assert not re.search(r"reviewed what [A-Z]", _page(preview, iso3)), iso3


def test_observers_see_the_joint_statements_that_they_joined(preview):
    for rec in bs.load_sponsorships():
        for iso3 in rec.get("associates") or []:
            page = _page(preview, iso3)
            signed = page[page.index('id="signed"'):page.index("</section>", page.index('id="signed"'))]
            assert rec["name"] in signed and "joined as an observer" in signed, iso3
