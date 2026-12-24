"""Small rendering regressions found by the 2026-10-19 gauntlet."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools import build_site as bs


@pytest.fixture(scope="module")
def deploy(tmp_path_factory):
    out = tmp_path_factory.mktemp("deploy")
    bs.build(out, preview=False)
    return out


def test_resolution_symbols_are_not_double_prefixed(deploy):
    # The corrections page quotes the old garbled symbol once, to say what was wrong.
    quoted = "appeared as &quot;A/RES/A/RES/78/241&quot;"
    for f in deploy.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        if f == deploy / "corrections.html":
            text = text.replace(quoted, "", 1)
        assert "A/RES/A/RES/" not in text, f.name


def test_every_page_carries_the_byline(deploy):
    for name in ("index.html", "votes.html", "state/USA.html", "404.html"):
        text = (deploy / name).read_text(encoding="utf-8")
        header = text[text.index("<header"):text.index("</header>")]
        assert header.count('href="https://www.walker-robinson.com">By Walker Robinson</a>') == 2, name


def test_no_page_denies_that_ai_tools_propose_positions(deploy):
    """AI tools proposed the first position for every reviewed country
    (docs/WHO_DRAFTED.md), so no page may say otherwise. The corrections page
    reports the old claim."""
    for f in deploy.rglob("*.html"):
        if f == deploy / "corrections.html":
            continue
        text = f.read_text(encoding="utf-8")
        for claim in ("No software classifies", "every judgment call", "Every judgment call", "researched and written by"):
            assert claim not in text, (f.name, claim)
