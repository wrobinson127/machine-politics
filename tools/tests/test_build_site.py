"""Tests for the site build: the approval gate, the both-direction guard,
absence-tier rendering, and determinism."""

import html
import json
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs
from tools import dossier_render


@pytest.fixture(scope="module")
def deploy(tmp_path_factory):
    out = tmp_path_factory.mktemp("deploy")
    manifest = bs.build(out, preview=False)
    return out, manifest


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    out = tmp_path_factory.mktemp("preview")
    manifest = bs.build(out, preview=True)
    return out, manifest


def test_both_direction_guard(deploy):
    """Invariant 8: every state in votes resolves to a page and back."""
    out, _ = deploy
    votes = bs.load_votes()
    pages = {p.stem for p in (out / "state").glob("*.html")}
    assert pages == set(votes["states"])
    assert len(pages) == 193
    table = (out / "states.html").read_text(encoding="utf-8")
    for iso3 in votes["states"]:
        assert f'href="state/{iso3}.html"' in table
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="states.html"' in index


def test_deploy_renders_zero_unapproved(deploy):
    out, manifest = deploy
    assert manifest["unapproved_rendered"] == 0
    written = json.loads((out / "build_manifest.json").read_text(encoding="utf-8"))
    assert written["unapproved_rendered"] == 0
    # the gate is per-coding: an approved coding's rationale renders on
    # deploy, an unapproved one's never does. (Before any approvals every
    # coding was unapproved; the first launch-set approvals landed
    # 2026-07-17.)
    html_blob = "".join(
        p.read_text(encoding="utf-8") for p in out.rglob("*.html")
    )
    # rationale prose is HTML-escaped when rendered (apostrophes become
    # entities); unescape the blob so raw markers compare naturally
    flat = html.unescape(" ".join(html_blob.split()))
    assert "draft-banner" not in html_blob
    assert "DRAFT" not in html_blob
    approved_seen = 0
    for state_file in sorted(config.STATES_DIR.glob("*.yaml")):
        data = yaml.safe_load(state_file.read_text(encoding="utf-8"))
        for coding in data.get("position_codings", []):
            marker = " ".join((coding.get("rationale") or "").split())[:60]
            if not marker:
                continue
            if coding.get("approved") is True:
                assert marker in flat, f"approved coding not rendered: {state_file.name}"
                approved_seen += 1
            else:
                assert marker not in flat, f"unapproved coding leaked: {state_file.name}"
    # guard against the whole loop silently matching nothing
    assert approved_seen >= 5


def test_deploy_states_show_absence_tiers_not_positions(deploy):
    out, _ = deploy
    usa = (out / "state" / "USA.html").read_text(encoding="utf-8")
    # The USA is coded (REG-SOFT, approved 2026-12-22) and its doctrine was
    # approved 2026-08-31, so both legitimately render. The gate itself is
    # exercised against a forced-unapproved copy in test_instruments_surfaces,
    # not here, so that approving real content never restales this test.
    assert "DoD Directive 3000.09" in usa  # approved doctrine renders
    assert "not yet reviewed by this site" not in usa
    assert "164 of 193 countries voted Yes" in usa  # the vote grids render
    assert "A/RES/80/57" in usa
    # A genuinely uncoded state must show absence tiers and NOT be located in
    # the position spectrum. Picked dynamically so future approvals do not
    # restale this test (the USA used to be this example until it was coded).
    picked = None
    for sf in sorted(config.STATES_DIR.glob("*.yaml")):
        d = yaml.safe_load(sf.read_text(encoding="utf-8"))
        if any(c.get("approved") is True for c in (d.get("position_codings") or [])):
            continue
        if (d.get("doctrine") or {}).get("approved") is True:
            continue
        page = out / "state" / f"{sf.stem}.html"
        if page.exists():
            picked = (sf.stem, page.read_text(encoding="utf-8"))
            break
    assert picked, "expected at least one uncoded state on deploy"
    iso, html = picked
    assert "not yet reviewed by this site" in html, iso
    assert 'class="spectrum' not in html, f"{iso} uncoded but located in spectrum"



def test_states_off_the_scale_get_no_spectrum(deploy):
    """NONE and AMBIG have no place on the most-binding-to-no-new-law scale,
    so their pages skip the peer grid instead of naming a state it omits."""
    out, _ = deploy
    checked = 0
    for sf in sorted(config.STATES_DIR.glob("*.yaml")):
        d = yaml.safe_load(sf.read_text(encoding="utf-8"))
        approved = [c for c in (d.get("position_codings") or []) if c.get("approved") is True]
        if not approved or approved[-1]["code"] not in ("NONE", "AMBIG"):
            continue
        html = (out / "state" / f"{sf.stem}.html").read_text(encoding="utf-8")
        assert 'class="spectrum' not in html, sf.stem
        checked += 1
    assert checked, "expected approved NONE or AMBIG states on deploy"
    assert 'class="spectrum' in (out / "state" / "USA.html").read_text(encoding="utf-8")


def test_a_position_that_was_interpreted_says_so_in_words(deploy):
    """A reading that the country did not state directly carries that limit
    beside it: on its page, in the table, and on its mark in other pages'
    position charts (Walker's review, 2026-12-23)."""
    out, _ = deploy
    limit = config.CONFIDENCE_PLAIN["INFERRED"]
    assert "not stated directly" in limit
    table = (out / "states.html").read_text(encoding="utf-8")
    usa = html.unescape((out / "state" / "USA.html").read_text(encoding="utf-8"))
    votes, checked = bs.load_votes(), 0
    _, _, states = bs.load_content()
    for iso3, cs in states.items():
        c = bs.current_position(cs, preview=False)
        if not c or c["confidence"] != "INFERRED" or c["code"] == "NONE":
            continue
        name = bs.state_display_name(iso3, votes, states)
        page = (out / "state" / f"{iso3}.html").read_text(encoding="utf-8")
        assert limit.capitalize() in page.split("</header>")[1], iso3
        row = table.split(f'href="state/{iso3}.html"')[1].split("</tr>")[0]
        assert limit in row, iso3
        if c["code"] != "AMBIG":
            said = f"{config.POSITION_PLAIN[c['code']]}, {limit}"
            assert usa.count(f'data-tip="{name}: {said}"') == 1, name
            # The spoken name also holds the two letters printed on the square.
            assert len(re.findall(rf'aria-label="{re.escape(name)} \([A-Z]{{2}}\): {re.escape(said)}"', usa)) == 1, name
        checked += 1
    assert checked

def test_preview_renders_drafts_behind_banner(preview):
    out, manifest = preview
    assert manifest["unapproved_rendered"] > 0
    usa = (out / "state" / "USA.html").read_text(encoding="utf-8")
    assert "draft-banner" in usa
    assert "DRAFT" in usa
    assert "Wants new rules, not a treaty" in usa
    assert "appropriate levels of human judgment" in usa


def test_votes_page_tallies(deploy):
    out, _ = deploy
    votes_html = (out / "votes.html").read_text(encoding="utf-8")
    if bs.load_yaml(config.CONTENT_DIR / "findings.yaml").get("approved"):
        assert "2023: 152 Yes, 4 No, 11 abstained" in votes_html
        assert "2024: 166 Yes, 3 No, 15 abstained" in votes_html
        assert "2025: 164 Yes, 6 No, 7 abstained" in votes_html
    else:
        assert "152 in favor, 4 against, 11 abstentions" in votes_html
        assert "166 in favor, 3 against, 15 abstentions" in votes_html
        assert "164 in favor, 6 against, 7 abstentions" in votes_html


def test_no_valence_hues_in_generated_output(deploy):
    """Invariant 5: no position renders red or green anywhere, and the
    integrity red appears only in css, never as an SVG band fill."""
    out, _ = deploy
    sources = {
        "index": (out / "index.html").read_text(encoding="utf-8"),
        "viz": (out / "js" / "viz.js").read_text(encoding="utf-8"),
        "tokens": (out / "css" / "tokens.css").read_text(encoding="utf-8"),
    }
    # preview renders position bands; scan those too (banner red excepted)
    preview_index = config.REPO_ROOT / ".scratch" / "preview" / "index.html"
    if preview_index.exists():
        sources["preview"] = re.sub(
            r'<div class="draft-banner".*?</div>', "",
            preview_index.read_text(encoding="utf-8"),
        )
    for name, text in sources.items():
        hexes = set(re.findall(r'fill="(#[0-9A-Fa-f]{6})"', text))
        hexes |= set(re.findall(r"background:(#[0-9A-Fa-f]{6})", text))
        hexes |= set(re.findall(r"--pos-[a-z]+:\s*(#[0-9A-Fa-f]{6})", text))
        for hexval in hexes:
            r, g, b = (int(hexval[i : i + 2], 16) for i in (1, 3, 5))
            assert not (r > g + 60 and r > b + 60), f"red fill {hexval} in {name}"
            assert not (g > r + 60 and g > b + 60), f"green fill {hexval} in {name}"
        if name != "tokens":  # tokens.css defines the variable; that is its job
            assert config.PALETTE["integrity_red"] not in text, name


def test_doctrine_absence_renders_exact_phrase(tmp_path):
    """Invariant 6: the mandated coverage phrasing, nothing else."""
    doctrine = {
        "status": "no_policy_identified",
        "approved": True,
        "as_of": "2026-02-01",
        "search_note": "Searched ministry publications.",
    }
    html_out = dossier_render.doctrine({"doctrine": doctrine}, {}, False, config.UPDATED_THROUGH)
    assert (
        "No published military policy on weapon autonomy found by this site, as of 2026-02-01"
        in html_out
    )
    assert "has no" not in html_out


def test_unapproved_doctrine_renders_as_not_reviewed(tmp_path, monkeypatch):
    """Gated doctrine falls back to the not-yet-reviewed card whatever its
    status says, so an unapproved finding never reaches a reader.

    Exercised against a forced-unapproved copy rather than whichever state is
    gated today: China used to be the example here until its review landed,
    and pinning to real editorial state is what restaled it."""
    work = tmp_path / "content"
    shutil.copytree(config.CONTENT_DIR, work)
    chn = work / "states" / "CHN.yaml"
    text = chn.read_text(encoding="utf-8")
    marker = "approved: true   # render-approved 2026-09-02"
    assert marker in text, "fixture expects the China doctrine approved"
    chn.write_text(text.replace(marker, "approved: false"), encoding="utf-8")
    monkeypatch.setattr(config, "CONTENT_DIR", work)
    monkeypatch.setattr(config, "STATES_DIR", work / "states")

    out = tmp_path / "dep"
    manifest = bs.build(out, preview=False)
    assert manifest["unapproved_rendered"] == 0
    page = (out / "state" / "CHN.html").read_text(encoding="utf-8")
    assert "Military policy not yet reviewed by this site" in page
    assert "No published military policy" not in page
    assert "intelligent warfare is on the horizon" not in page  # the quote


def test_approved_doctrine_absence_renders_its_finding(deploy):
    """The approved-side counterpart, so the guarantee above cannot pass by
    the absence card being broken for everyone."""
    out, _ = deploy
    chn = (out / "state" / "CHN.html").read_text(encoding="utf-8")
    assert "No published military policy on weapon autonomy found by this site" in chn
    assert "Military policy not yet reviewed by this site" not in chn


def test_build_is_deterministic(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    bs.build(a, preview=False)
    bs.build(b, preview=False)
    for rel in ("index.html", "votes.html", "state/USA.html", "assets/world.json"):
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


def test_deploy_build_refuses_to_render_unapproved():
    """The hard exclusion is a refusal, not a filter that can silently fail."""
    dirty = {"unapproved_rendered": 1}
    with pytest.raises(SystemExit, match="refusing"):
        bs.assert_deploy_clean(dirty, preview=False)
    # the same manifest is fine in preview mode, which never deploys
    bs.assert_deploy_clean(dirty, preview=True)
    bs.assert_deploy_clean({"unapproved_rendered": 0}, preview=False)


def test_a_keyboard_user_can_pass_the_long_runs_of_links(deploy):
    """Every page starts with a link to its main part; the country squares and
    the table of documents have one too, and each lands on something."""
    out, _ = deploy
    for path in out.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert text.split("<body>")[1].lstrip().startswith('<a class="skip" href="#main">'), path.name
        for target in re.findall(r'<a class="skip" href="#([^"]+)"', text):
            assert text.count(f'id="{target}"') == 1, (path.name, target)
        assert ('class="spectrum"' in text) == ('href="#evidence"' in text), path.name


def test_timeline_marks_do_not_cover_each_other(deploy):
    """Two marks on the same level stand at least a click size apart in each
    layout, and the track is as tall as its highest mark."""
    out, _ = deploy
    lanes = 0
    for path in (out / "state").glob("*.html"):
        for tall, marks in re.findall(r'<div class="track"([^>]*)>(.*?)</div>', path.read_text(encoding="utf-8")):
            styles = re.findall(r'class="tmark"[^>]*? style="left:([\d.]+)%([^"]*)"', marks)
            assert len(styles) == marks.count('class="tmark"'), path.name
            for layout, width in dossier_render.TRACK_WIDTHS.items():
                def level(style, name):
                    found = re.search(rf"--{name}:(\d+)", style)
                    return int(found.group(1)) if found else 0
                by_level = {}
                for left, style in styles:
                    by_level.setdefault(level(style, layout), []).append(float(left) / 100 * width)
                assert level(tall, f"most-{layout}") == max(by_level, default=0), path.name
                for places in by_level.values():
                    assert all(b - a >= 24 for a, b in zip(places, places[1:])), (path.name, layout)
            lanes += 1
    assert lanes
