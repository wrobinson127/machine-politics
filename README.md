# Machine Politics

[![ci](https://github.com/wrobinson127/machine-politics/actions/workflows/ci.yml/badge.svg)](https://github.com/wrobinson127/machine-politics/actions/workflows/ci.yml)

Where every country stands on lethal autonomous weapons systems: recorded votes, official statements, and national policy, tracked as they shift over time.

**Live: [machinepolitics.walker-robinson.com](https://machinepolitics.walker-robinson.com)**

Machine Politics is researched and written by [Walker Robinson](https://walker-robinson.com), who works on AI policy and national security, including autonomous weapons. Every judgment call is his own.

![Machine Politics: where every country stands on lethal autonomous weapons](site/assets/og-card.png)

Positions are trajectories, not snapshots. This repository builds a static site whose home page is a globe of the 193 member states, colored by position, that flattens into an equal-area world map; the same 193 states then lift off the map as dots to show how they voted and what they want. A second figure traces each state's 2023, 2024, 2025 and 2026 votes to its position, and the Votes page seats the General Assembly as a hemicycle. Every coding traces to a dated, linked primary source, quoted where an English text exists. The site takes no position on whether autonomous weapons should be banned or regulated. It records who says what.

## How it fits together

```
.scratch/source/          official UN voting dataset (manual download only, never committed)
data/source/a_res_81_59_page.csv  the 2026 roll call, read on its UN record page
tools/votes_extract.py    -> data/source/ga_voting_extract.csv.gz  (579 rows + provenance header)
                          -> data/derived/votes.json.gz            (per-state trajectories, ISO alpha-3)
content/                  the claim-bearing layer: rubric, per-state codings, source registry, page prose
tools/validate_content.py enforces the evidence schema, the approval gate, and the prohibited-claim class
tools/build_site.py       -> site/  (static, deterministic, hard-excludes unapproved content)
```

The analyst of record approves every coded position, shift event, doctrine claim, and analyst sentence before it renders. Tooling drafts and checks; it does not decide. The deploy build refuses to ship unapproved content, and CI asserts the committed site is byte-identical to a fresh rebuild.

## What is engineered here

- **An approval gate, not a review step.** Every coded position, shift, doctrine claim and analyst sentence carries `approved: true` or it does not render. The deploy build refuses to ship otherwise, and the gate is tested by forcing it open and confirming that tests fail.
- **A freshness gate.** `site/` is a committed artifact. CI rebuilds it from source and fails on a single differing byte, so the published site can never drift from the content files that justify it.
- **Evidence rules in code.** The validator rejects any coding whose only evidence is an endorsement, a sponsorship or a policy document, enforces verbatim quotes, and refuses an entire class of claim the methodology forbids.
- **Readable without color vision.** Six of the position hues collide under simulated color-vision deficiency, and a palette search proved no repalette fixes it, so every category carries a texture as well as a hue. The guarantee is a test, not a design note.
- **Nothing silently absent.** Content-hashed asset URLs, pinned subresource-integrity hashes checked against the CDN, and a build that warns when a record would render nothing: each exists because an earlier version shipped with every gate green and a feature quietly missing.

As of December 2026: all 193 member states' votes on the 2023, 2024, 2025 and 2026 resolutions, 192 states reviewed (109 with a stated position, 83 where none was found; Iceland is held pending its written statements), the national-policy record reviewed for all seven major powers on the coverage list, and a dated log for the Seventh Review Conference of the CCW (16 to 20 November 2026).

## Commands

```
pip install -r requirements.txt
python -m pytest tools/tests -q        # full test suite
python tools/validate_content.py       # content schema + claim rules
python tools/votes_extract.py          # rebuild extract + derived votes (needs the source CSV)
python tools/votes_extract.py --from-extract   # rebuild derived votes from the committed files
python tools/build_site.py             # build the deploy site into site/
python tools/build_site.py --preview   # draft preview with DRAFT banner, .scratch/preview/, localhost only
```

## Data and licensing

Three regimes, split on purpose:

- **UN-derived vote extracts** (`data/`, plus the test fixture): © United Nations, non-commercial with attribution, per the [UN Digital Library terms](https://digitallibrary.un.org/pages/?ln=en&page=tos). The raw dataset is never committed and never fetched by tooling.
- **Project-coded data** (`content/`): CC BY 4.0.
- **Code**: MIT.

Composite files follow the stricter terms. Details in [DATA_LICENSE.md](DATA_LICENSE.md).

## Verification

Verification is enforced in code rather than recorded in a report. `tools/votes_extract.py` refuses to write output unless every resolution reconciles: 193 rows, no duplicate states, and tallies that match both the expected plenary results and the totals embedded in the dataset itself. The test suite holds the approval gate, the freshness gate, the color-vision guarantee, and the source-pinning checks. The approval, color-vision, asset-version and source-pinning guards are mutation-tested: each was deliberately broken and the suite confirmed to catch it, so a guard that stopped working could not pass as one that works. The methodology is in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).
