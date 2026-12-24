"""UPDATED_THROUGH is the date the record is current to. It ends the board
axis and stamps every "as of" phrase on the site, so if it falls behind the
content it makes the site claim less than it holds, and if it runs ahead it
claims a review that never happened. Both are truth problems, and neither is
visible in a build that succeeds. This holds it to the content."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs


def _approved_dates():
    _, _, states = bs.load_content()
    out = []
    for iso3, cs in states.items():
        for c in cs.get("position_codings") or []:
            if bs.is_approved(c):
                out.append((f"{iso3} coding", bs.iso(c["as_of"])))
                # A dated statement quoted under an approved reading is a
                # fact the record reaches (config: "the latest dated review
                # or fact across approved content"), added 2026-10-19 when
                # approved evidence first ran past the latest as_of.
                for e in c.get("evidence") or []:
                    out.append((f"{iso3} evidence", bs.iso(e["date"])))
        for s in cs.get("shift_events") or []:
            if bs.is_approved(s):
                out.append((f"{iso3} shift", bs.iso(s["date"])))
                for e in s.get("evidence") or []:
                    out.append((f"{iso3} shift evidence", bs.iso(e["date"])))
        d = cs.get("doctrine") or {}
        if bs.is_approved(d) and d.get("as_of"):
            out.append((f"{iso3} doctrine review", bs.iso(d["as_of"])))
    conf = bs.load_conference()
    if conf and bs.is_approved(conf):
        for ev in conf.get("events") or []:
            if bs.is_approved(ev):
                out.append((f"conference {ev['id']}", bs.iso(ev["date"])))
    for p in bs.load_pending_votes(preview=False):
        out.append((f"vote {p['key']}", bs.iso(p["adopted"])))
    return out


def test_updated_through_is_not_behind_any_approved_record():
    late = [(w, d) for w, d in _approved_dates() if d > config.UPDATED_THROUGH]
    assert not late, (
        f"UPDATED_THROUGH is {config.UPDATED_THROUGH} but approved records "
        f"are dated later: {sorted(late, key=lambda x: x[1])[-5:]}")


def test_updated_through_is_a_date_the_record_actually_reaches():
    """Guards the other direction: the constant must equal the latest
    approved date, not float ahead of it."""
    latest = max(d for _, d in _approved_dates())
    assert config.UPDATED_THROUGH == latest, (
        f"UPDATED_THROUGH is {config.UPDATED_THROUGH}; the latest approved "
        f"record is {latest}. Set the constant to the record, not to a date "
        "nothing was reviewed on.")


def test_every_page_dates_the_positions_by_the_last_full_review():
    """POSITIONS_REVIEWED is the last full review, set by hand. The header and
    footer of every page show that setting, whatever the newest reading is."""
    full = f"Last full review of positions {config.POSITIONS_REVIEWED}"
    latest = f"Latest position update {config.POSITIONS_UPDATED}"
    pages = [p for p in config.SITE_DIR.rglob("*.html")]
    assert len(pages) > 193
    for path in pages:
        text = path.read_text(encoding="utf-8")
        assert text.count("Last full review of positions ") == text.count(full) == 2, path.name
        assert text.count("Latest position update ") == text.count(latest) == 2, path.name


def test_the_latest_position_update_is_the_latest_approved_reading():
    """Each approved reading carries its approval date in a comment on the
    flag's line. A new one that leaves POSITIONS_UPDATED behind fails here."""
    dates = [d for path in (config.CONTENT_DIR / "states").glob("*.yaml")
             for d in re.findall(r"^    approved: true\s*#.*?(\d{4}-\d\d-\d\d)",
                                 path.read_text(encoding="utf-8"), re.M)]
    assert config.POSITIONS_UPDATED == max(dates)


def test_the_full_review_date_is_never_ahead_of_the_readings():
    _, _, states = bs.load_content()
    latest = max(bs.iso(c["as_of"]) for cs in states.values()
                 for c in cs.get("position_codings") or [] if bs.is_approved(c))
    assert config.POSITIONS_REVIEWED <= latest


def test_the_conference_label_names_the_conference_log():
    """The header and footer date the conference log by its own latest entry,
    not by UPDATED_THROUGH, which a later state paper can move."""
    conf = bs.load_conference()
    latest = max(bs.iso(e["date"]) for e in conf["events"] if bs.is_approved(e))
    assert config.CONFERENCE_LOG_THROUGH == latest
    label = f"Conference log through {config.CONFERENCE_LOG_THROUGH}"
    for path in config.SITE_DIR.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert text.count("Conference log through ") == text.count(label) == 2, path.name


def test_state_timeline_axis_reaches_the_record():
    """Marks past the end of the axis are drawn at its edge, on a wrong date.
    Found 2026-12-22: the axis stopped at June 2026."""
    from tools import dossier_render
    assert dossier_render.CAD_END.isoformat() >= config.UPDATED_THROUGH
