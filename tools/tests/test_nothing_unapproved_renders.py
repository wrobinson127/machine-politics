"""Nothing without `approved: true` reaches the deployed site, from any content
file. Found 2026-12-22: state pages drew every record in sponsorships.yaml and
endorsements.yaml, and every military-policy context note, whatever its flag
said, while the manifest reported them as not rendered. So this test reads the
built files, not the manifest.

Not covered, by design: eras (labelled context data with their own check),
sources.yaml (a registry of titles and links with no approval flag) and
corpus.yaml (not read by any page)."""

import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from config import config
from tools import build_site as bs

MARK = "ZZUNAPPROVED"
GATED_WHOLE = ("rubric.yaml", "viz.yaml", "findings.yaml", "landing.yaml", "conference.yaml")
PENDING_SAMPLE = Path(__file__).parent / "fixtures" / "votes_pending_sample.yaml"
OUT_OF_SCOPE = {"sources.yaml", "corpus.yaml"}


def _edit(work, name, fn):
    path = work / name
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
                    encoding="utf-8")


def _build(work, out, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", work)
    bs.build(out, preview=False)
    leaks = {}
    for path in out.rglob("*"):
        # the manifest lists the ids of unrendered entries on purpose
        if path.name != "build_manifest.json" and path.suffix in (".html", ".js", ".json", ".csv", ".xml", ".txt", ".css"):
            text = path.read_text(encoding="utf-8")
            if MARK in text:
                i = text.index(MARK)
                leaks[str(path.relative_to(out))] = text[max(0, i - 80):i + 60]
    return leaks


def test_every_content_file_is_accounted_for():
    known = set(GATED_WHOLE) | OUT_OF_SCOPE | {
        "endorsements.yaml", "sponsorships.yaml", "votes_pending.yaml",
        "resolution_notes.yaml"}
    assert {p.name for p in config.CONTENT_DIR.glob("*.yaml")} == known, (
        "a content file was added or removed: give it a sentinel below")


@pytest.mark.parametrize("flag", [False, None])
def test_unapproved_entries_never_render(tmp_path, monkeypatch, flag):
    """flag None is an entry with no approved key at all."""
    work = tmp_path / "content"
    shutil.copytree(config.CONTENT_DIR, work)

    def mark(entry, *keys):
        entry = {**entry, **{k: f"{MARK} {k}" for k in keys}}
        entry.pop("approved", None)
        if flag is not None:
            entry["approved"] = flag
        return entry

    def state(d):
        c = d["position_codings"][-1]
        d["position_codings"].append(mark(c, "rationale", "scope_note"))
        d.setdefault("shift_events", []).append(mark(
            {"date": "2026-11-01", "from": c["code"], "to": c["code"],
             "confidence": "EXPLICIT", "evidence": c["evidence"]}, "rationale"))
        doc = d["doctrine"]
        doc["entries"].append(mark(doc["entries"][0], "title", "note"))
        doc.setdefault("context", []).append(mark({}, "note"))
        doc["context"].append(mark({"date": "2026-01-01", "url": "https://example.org"},
                                   "note", "title"))

    _edit(work, "states/USA.yaml", state)
    _edit(work, "endorsements.yaml", lambda d: d["instruments"].append(
        mark({**d["instruments"][0], "id": f"{MARK}-e"}, "name", "note")))
    _edit(work, "sponsorships.yaml", lambda d: d["records"].append(
        mark({**d["records"][0], "instrument_id": f"{MARK}-s"}, "name", "note")))
    _edit(work, "votes_pending.yaml", lambda d: d.update(
        pending=[mark(p, "title", "symbol") for p in yaml.safe_load(
            PENDING_SAMPLE.read_text(encoding="utf-8"))["pending"]]))
    _edit(work, "resolution_notes.yaml", lambda d: d.update(
        notes=[mark(n, "text_url", "transcript_url") for n in d["notes"]]))
    _edit(work, "conference.yaml", lambda d: d["events"].append(
        mark({**d["events"][0], "id": "zz"}, "title", "text")))
    assert _build(work, tmp_path / "out", monkeypatch) == {}


def test_unapproved_whole_files_never_render(tmp_path, monkeypatch):
    work = tmp_path / "content"
    shutil.copytree(config.CONTENT_DIR, work)

    def poison(node):
        if isinstance(node, dict):
            return {k: poison(v) for k, v in node.items()}
        if isinstance(node, list):
            return [poison(v) for v in node]
        return f"{MARK} {node}" if isinstance(node, str) and " " in node else node

    for name in GATED_WHOLE:
        def fn(d):
            new = poison(d)
            new["approved"] = False
            d.clear()
            d.update(new)
        _edit(work, name, fn)
    pages = sorted((work / "pages").glob("*.md"))
    assert pages
    for path in pages:
        text = path.read_text(encoding="utf-8").replace("approved: true", "approved: false")
        path.write_text(text + f"\n{MARK} page text.\n", encoding="utf-8")
    assert _build(work, tmp_path / "out", monkeypatch) == {}
