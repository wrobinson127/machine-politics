"""The page of pledges, resolutions and papers: its approval gate (deploy
shell vs preview render), both-direction integrity for endorsement and
sponsorship rows, hue discipline, the military policy gate on the country
pages, and deterministic rebuilds."""

import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs


@pytest.fixture(scope="module")
def deploy(tmp_path_factory):
    out = tmp_path_factory.mktemp("deploy_inst")
    manifest = bs.build(out, preview=False)
    return out, manifest


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    out = tmp_path_factory.mktemp("preview_inst")
    manifest = bs.build(out, preview=True)
    return out, manifest


def test_the_header_is_five_links_and_every_page_is_reachable(deploy):
    out, _ = deploy
    page = (out / "index.html").read_text(encoding="utf-8")
    head = page[page.index('class="masthead"'):page.index("<main")]
    foot = page[page.index("<footer"):]
    links = re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', head[head.index("<nav"):])
    assert [t for _, t in links] == ["Map", "Votes", "Countries", "Conference", "Method"]
    for rel in ("instruments", "methodology", "rubric", "corrections", "about"):
        assert f'href="{rel}.html"' in foot, rel


def test_deploy_instruments_is_a_factual_shell(tmp_path, monkeypatch):
    """The gate, tested on the mechanism rather than on today's editorial
    state. The instruments were approved on 2026-08-24, so this no longer
    holds for the live content and is exercised against an unapproved copy:
    gated instruments produce the prose-shell pattern with no rows, no
    scripts and no surfaces. The live-approved counterpart is the test
    below."""
    work = tmp_path / "content"
    shutil.copytree(config.CONTENT_DIR, work)
    for name in ("endorsements.yaml", "sponsorships.yaml"):
        path = work / name
        text = path.read_text(encoding="utf-8")
        assert "approved: true" in text, f"fixture expects {name} approved"
        path.write_text(text.replace("approved: true", "approved: false"),
                        encoding="utf-8")
    monkeypatch.setattr(config, "CONTENT_DIR", work)

    out = tmp_path / "dep"
    manifest = bs.build(out, preview=False)
    html = (out / "instruments.html").read_text(encoding="utf-8")
    assert "once the analyst of record approves them" in html
    assert "instrument-grid" not in html
    assert 'href="state/' not in html
    for marker in ("XKX", "Kosovo", "Palestine", "endorser"):
        assert marker not in html
    ends = [e for e in manifest["entries"]
            if str(e["kind"]).startswith("endorsement_instrument:")]
    recs = [e for e in manifest["entries"]
            if str(e["kind"]).startswith("sponsorship_record:")]
    assert len(ends) == 4
    assert len(recs) == 7
    assert all(not e["rendered"] and not e["approved"] for e in ends + recs)


def test_deploy_instruments_render_once_approved(deploy):
    """The other half of the gate, against the live content as approved on
    2026-08-24: the rosters and the grid ship in the
    deploy artifact, and the manifest records every record as approved and
    rendered with nothing unapproved leaking through."""
    out, manifest = deploy
    html = (out / "instruments.html").read_text(encoding="utf-8")
    assert manifest["unapproved_rendered"] == 0
    assert "analyst of record" not in html
    assert "2023-02-16, 58 on the list" in html
    assert 'id="instrument-grid"' in html
    # The count-only Blueprint still renders its honest zero-row disclosure
    # rather than a roster it does not have.
    assert "61 supporting countries" in html
    ends = [e for e in manifest["entries"]
            if str(e["kind"]).startswith("endorsement_instrument:")]
    recs = [e for e in manifest["entries"]
            if str(e["kind"]).startswith("sponsorship_record:")]
    assert len(ends) == 4 and len(recs) == 7
    # a record renders exactly when it is approved, never otherwise
    assert all(e["rendered"] == e["approved"] for e in ends + recs)
    assert sum(e["approved"] for e in recs) >= 6


def test_preview_instruments_renders_everything(preview):
    out, manifest = preview
    html = (out / "instruments.html").read_text(encoding="utf-8")
    # server-rendered endorsement record
    assert "2023-02-16, 58 on the list" in html
    assert html.count("On the list, not UN member states") >= 2
    assert "Kosovo" in html and "Palestine" in html
    # Blueprint renders its count-only note honestly, with zero rows
    assert "61 supporting countries" in html
    # sponsorship records with associates and non-member notes
    assert "Draft articles on autonomous weapon systems" in html
    assert "Associated with it as observers" in html
    # the grid: one row per member state, and every column heading opens its
    # document further down the page
    grid = html[html.index('id="instrument-grid"'):html.index("</table>")]
    assert grid.count('<tr><th scope="row">') == 193
    assert 'class="ig-on"' in grid
    targets = re.findall(r'<th scope="col"><a href="#([^"]+)"', grid)
    assert len(targets) == 10
    for t in targets:
        assert f'<details id="{t}"' in html, t
    ends = [e for e in manifest["entries"]
            if str(e["kind"]).startswith("endorsement_instrument:")]
    assert all(e["rendered"] for e in ends)


def test_countries_topojson_never_ships(deploy, preview):
    """The world-atlas TopoJSON lives in data/source; no output artifact
    carries it, and the committed deploy dir carries no copy either."""
    assert bs.COUNTRIES_TOPOJSON == config.DATA_SOURCE_DIR / "countries-110m.json"
    assert bs.COUNTRIES_TOPOJSON.exists()
    for out, _ in (deploy, preview):
        assert not list(Path(out).rglob("countries-110m.json"))
    assert not list(config.SITE_DIR.rglob("countries-110m.json"))


def test_both_direction_integrity(preview):
    """Every iso3 in the endorsement and sponsorship records resolves to a
    state page link, or carries a rendered non-member note."""
    out, _ = preview
    html = (out / "instruments.html").read_text(encoding="utf-8")
    votes = bs.load_votes()
    members = set(votes["states"])
    endorsements = yaml.safe_load(
        (config.CONTENT_DIR / "endorsements.yaml").read_text(encoding="utf-8")
    )["instruments"]
    sponsorships = yaml.safe_load(
        (config.CONTENT_DIR / "sponsorships.yaml").read_text(encoding="utf-8")
    )["records"]
    seen_member, seen_non_member, names = set(), set(), {}
    for inst in endorsements:
        for row in inst.get("states") or []:
            (seen_member if row["iso3"] in members else seen_non_member).add(row["iso3"])
            names[row["iso3"]] = row.get("name_as_listed")
    for rec in sponsorships:
        for iso3 in (rec.get("members") or []) + (rec.get("associates") or []):
            (seen_member if iso3 in members else seen_non_member).add(iso3)
        for nm in rec.get("non_members") or []:
            seen_non_member.add(nm["iso3"])
            names[nm["iso3"]] = nm["name_as_listed"]
    assert seen_member <= members, "member rows must be UN member states"
    for iso3 in sorted(seen_member):
        assert f'href="state/{iso3}.html"' in html, iso3
        assert (out / "state" / f"{iso3}.html").exists(), iso3
    for iso3 in sorted(seen_non_member):
        assert f"<li>{names[iso3]}<br>" in html, f"non-member {iso3} needs a rendered note"
        assert not (out / "state" / f"{iso3}.html").exists(), iso3


HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")


def _assert_no_valence(text, where):
    for hexval in set(HEX_RE.findall(text)):
        r, g, b = (int(hexval[i:i + 2], 16) for i in (0, 2, 4))
        assert not (r > g + 60 and r > b + 60), f"red hue #{hexval} in {where}"
        assert not (g > r + 60 and g > b + 60), f"green hue #{hexval} in {where}"


def test_no_valence_hues_in_new_outputs(preview):
    """No red, no green: not in the instrument hues, not in the map data,
    not in the timeline. Non-endorsement is paper, never an opposing color."""
    out, _ = preview
    for rel in ("instruments.html", "state/USA.html", "js/site.js"):
        _assert_no_valence((out / rel).read_text(encoding="utf-8"), rel)
    html = (out / "instruments.html").read_text(encoding="utf-8")
    assert config.PALETTE["integrity_red"] not in html


def _content_with_usa_doctrine_gated(tmp_path, monkeypatch):
    """A copy of the live content with the USA doctrine forced unapproved.

    The USA doctrine was approved on 2026-08-31, and it was the only state
    carrying doctrine entries that were ever gated, so the gate can no longer
    be exercised against live content at all. Testing the mechanism instead of
    today's editorial state is also what keeps these tests from restaling the
    next time something is approved.

    STATES_DIR is bound at import from CONTENT_DIR, so it does not follow a
    CONTENT_DIR monkeypatch and has to be redirected on its own.
    """
    work = tmp_path / "content"
    shutil.copytree(config.CONTENT_DIR, work)
    usa = work / "states" / "USA.yaml"
    text = usa.read_text(encoding="utf-8")
    marker = "approved: true   # render-approved 2026-08-31"
    assert text.count(marker) == 2, (
        "fixture expects the USA doctrine block and its entry both approved")
    usa.write_text(text.replace(marker, "approved: false"), encoding="utf-8")
    monkeypatch.setattr(config, "CONTENT_DIR", work)
    monkeypatch.setattr(config, "STATES_DIR", work / "states")
    return work


def test_policy_deploy_excludes_unapproved(tmp_path, monkeypatch):
    """The gate, tested on the mechanism: with the doctrine unapproved, deploy
    keeps the not-yet-reviewed line and leaks no quote or date."""
    _content_with_usa_doctrine_gated(tmp_path, monkeypatch)
    out = tmp_path / "dep"
    manifest = bs.build(out, preview=False)
    assert manifest["unapproved_rendered"] == 0

    usa = (out / "state" / "USA.html").read_text(encoding="utf-8")
    assert "Military policy not yet reviewed by this site" in usa
    assert "DoD Directive" not in usa
    assert "appropriate levels of human judgment" not in usa  # the quote
    assert "2023-01-25" not in usa


def test_policy_deploy_renders_approved_doctrine(deploy):
    """The approved-side counterpart: the guarantee above must be the gate
    doing its job, not the section being broken for everyone."""
    out, _ = deploy
    usa = (out / "state" / "USA.html").read_text(encoding="utf-8")
    assert "DoD Directive 3000.09" in usa
    assert "2023-01-25" in usa
    assert "Obama administration" in usa  # the policies by administration
    assert "Military policy not yet reviewed by this site" not in usa


def test_policy_preview_chips_unapproved_entries(tmp_path, monkeypatch):
    """Preview renders gated doctrine, but has to say it is gated."""
    _content_with_usa_doctrine_gated(tmp_path, monkeypatch)
    out = tmp_path / "prev"
    bs.build(out, preview=True)
    usa = (out / "state" / "USA.html").read_text(encoding="utf-8")
    assert "DoD Directive" in usa, "preview should still render gated doctrine"
    policy = usa[usa.index('id="policy"'):]
    assert "draft-chip" in policy[policy.index("DoD Directive"):][:300]


def test_rebuilds_are_byte_identical(tmp_path):
    for mode in (False, True):
        a, b = tmp_path / f"a{mode}", tmp_path / f"b{mode}"
        bs.build(a, preview=mode)
        bs.build(b, preview=mode)
        rels = ["instruments.html", "state/USA.html", "css/tokens.css"]
        if mode:
            rels += ["states.html", "js/site.js"]
        for rel in rels:
            assert (a / rel).read_bytes() == (b / rel).read_bytes(), (mode, rel)
