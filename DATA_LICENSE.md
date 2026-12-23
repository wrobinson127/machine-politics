# Data license

This repository carries three kinds of data. They carry different terms. The split matters, so read all of them.

## 1. Project-coded data (CC BY 4.0)

The coded positions, shift events, confidence tiers, rubric, and analyst notes in `content/` are original work by Walker Robinson. They are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

You may share and adapt this data for any purpose, including commercial use, with attribution:

> Machine Politics, Walker Robinson, machinepolitics.walker-robinson.com

## 2. UN-derived vote extracts (UN terms, non-commercial)

The files `data/source/ga_voting_extract.csv.gz` and `tools/tests/fixtures/ga_voting_sample.csv` (a test fixture) derive from the United Nations General Assembly voting dataset published by the UN Digital Library. `data/derived/votes.json.gz` combines that extract with the 81/59 list described below.

© United Nations, 2026, https://digitallibrary.un.org, downloaded on 2026-07-16.

The votes on resolution 81/59 are not from that download. `data/source/a_res_81_59_page.csv` was read on the page of UN Digital Library record 4134774, https://digitallibrary.un.org/record/4134774, on 2026-12-23. © United Nations, 2026. The paragraph and committee votes in `content/resolution_notes.yaml` come from the UN's automatic transcripts of the two meetings and UN press release GA/DIS/3781, and `tools/tests/fixtures/votes_pending_sample.yaml` also uses press release GA/12813.

Per the UN Digital Library terms of use, this material is made available for non-commercial use with attribution. The CC BY 4.0 grant in section 1 does NOT apply to these files. If you reuse the vote extracts, you take them under the UN's terms, not ours.

## 3. Basemap boundaries (public domain)

Basemap boundaries: `data/source/countries-110m.json` derives from [world-atlas](https://github.com/topojson/world-atlas) (Natural Earth data, public domain).

## Boundary rule

Any file that mixes both layers (for example, a state page that shows votes next to coded positions) is a composite. Reuse of the vote facts inside it follows section 2. Reuse of the coding follows section 1. When in doubt, treat the stricter terms as controlling.

Code in this repository is separately licensed under MIT. See `LICENSE`.
