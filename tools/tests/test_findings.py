"""Finding titles, the home number and figure source lines
(content/findings.yaml). Claim-bearing copy: gated, and every number in it is
computed by the build, never typed."""

import re

from config import config
from tools import build_site as bs
from tools import validate_content as vc


def _rows():
    votes = bs.load_votes()
    _, _, content_states = bs.load_content()
    rows, _ = bs.viz_payload(votes, content_states, False, bs.load_viz_copy(False))
    return votes, rows


def test_stats_are_computed_from_the_data():
    votes, rows = _rows()
    s = bs.finding_stats(votes, rows)
    keys = list(config.LAWS_RESOLUTIONS)
    assert s["yes2025"] == votes["resolutions"][keys[-1]]["tally"]["yes"]
    assert s["lbiban"] == sum(1 for r in rows if r["p"] == "LBI-BAN")
    assert s["none"] == sum(1 for r in rows if r["p"] == "NONE")
    assert 0 < s["straight"] <= s["yes2025"]
    assert s["reviewed"] == config.POSITIONS_REVIEWED


def test_numbers_are_placeholders_not_typed():
    copy = bs.load_yaml(config.CONTENT_DIR / "findings.yaml")
    for key in ("strands_heading", "resolution_heading", "matrix_caption"):
        text = re.sub(r"[{]\w+[}]", "", copy[key])
        # The years of the three resolutions are names, not counts.
        assert not re.search(r"\d", re.sub(r"\b202[345]\b", "", text)), key


def test_deploy_follows_the_gate():
    copy = bs.load_yaml(config.CONTENT_DIR / "findings.yaml")
    index = (config.SITE_DIR / "index.html").read_text(encoding="utf-8")
    assert ('class="hero-num"' in index) == bool(copy.get("approved"))


def test_approved_findings_fill_from_stats():
    votes, rows = _rows()
    stats = bs.finding_stats(votes, rows)
    findings = bs.load_findings(preview=True)
    copy = bs.apply_findings(bs.load_viz_copy(False), findings, stats)
    assert str(stats["straight"]) in copy["strands_heading"]
    assert str(stats["moved2025"]) in copy["strands_heading"]
    # the finding is filled at build time; only the figure's own {vote2025}
    # (filled by viz.js) may remain in the caption after it
    assert str(stats["yes2025"]) in copy["captions"]["matrix"]
    assert set(re.findall(r"[{](\w+)[}]", copy["captions"]["matrix"])) <= {"vote2025"}
    assert (f"last full review {config.POSITIONS_REVIEWED}, latest update "
            f"{config.POSITIONS_UPDATED}") in copy["source_vp"]


def test_validator_rejects_unknown_placeholders(tmp_path):
    src = (config.CONTENT_DIR / "findings.yaml").read_text(encoding="utf-8")
    bad = src.replace("{straight}", "{typed}")
    path = tmp_path / "findings.yaml"
    path.write_text(bad, encoding="utf-8")
    errors = vc.Errors()
    vc.check_findings(errors, path)
    assert any("unknown placeholder" in str(e) for e in errors.items)
