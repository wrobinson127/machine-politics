# Data license

This repository carries three kinds of data. They carry different terms. The split matters, so read all of them.

## 1. Project-coded data (CC BY 4.0)

The coded positions, shift events, confidence tiers, rubric, and analyst notes in `content/` are original work by Walker Robinson. They are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

You may share and adapt this data for any purpose, including commercial use, with attribution:

> Machine Politics, Walker Robinson, machinepolitics.walker-robinson.com

## 2. UN-derived vote extracts (UN terms, non-commercial)

The files `data/source/ga_voting_extract.csv.gz`, `data/derived/votes.json.gz`, and the test fixture `tools/tests/fixtures/ga_voting_sample.csv` derive from the United Nations General Assembly voting dataset published by the UN Digital Library.

© United Nations, 2026, https://digitallibrary.un.org, downloaded on 2026-07-16.

The count and the named votes for resolution 81/59 in `content/votes_pending.yaml` are not from that download. They come from UN press releases GA/12813 and GA/DIS/3781 and the UN's automatic transcripts of the two meetings.

Per the UN Digital Library terms of use, this material is made available for non-commercial use with attribution. The CC BY 4.0 grant in section 1 does NOT apply to these files. If you reuse the vote extracts, you take them under the UN's terms, not ours.

## 3. Basemap boundaries (public domain)

Basemap boundaries: `data/source/countries-110m.json` derives from [world-atlas](https://github.com/topojson/world-atlas) (Natural Earth data, public domain).

## Boundary rule

Any file that mixes both layers (for example, a state page that shows votes next to coded positions) is a composite. Reuse of the vote facts inside it follows section 2. Reuse of the coding follows section 1. When in doubt, treat the stricter terms as controlling.

Code in this repository is separately licensed under MIT. See `LICENSE`.
