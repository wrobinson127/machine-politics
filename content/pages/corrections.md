---
approved: true   # approved by the analyst 2026-12-23
title: Corrections
---
Machine Politics reads what governments say about autonomous weapons and sorts each country by what it wants, from "Wants a treaty with bans" to "No new rules". Sometimes it gets a country wrong, or a date, a source or a sentence. This page lists those mistakes and what was done about them.

A country changing its position is not a correction, and neither is a new vote or a new paper. Those go on the country's own page. Typos and layout fixes are not listed. Dates are US Eastern time.

The site went live on 14 September 2026, and its first fixes came on 19 October. For another month this page still said there was nothing to correct. After that it was blank except for a placeholder, until this list went up. The site also promised a notice on the page of any country whose position was replaced. That notice was never built, so replaced positions are recorded here instead.

## Corrections

### 24 December 2026: Countries with no stated position

The pages of 83 countries said that this site had reviewed what the country has said and found no stated position. For many of them, some statements had not been read, or the search did not go back before 2023. Each page now says that the site searched, where it looked and which statements it knows it has not read. The page for Bosnia and Herzegovina had also missed a reply that the country sent to the UN Secretary-General in June 2024. No country's position changed.

### 24 December 2026: Joint statements

The Methodology page said the lists of who signed what were complete. The joint statement read out in Geneva in August 2026 was missing. Countries that joined the September 2025 statement as observers, such as Samoa, did not see it on their own pages. Both are fixed, and the Methodology page now says that other joint papers and statements may be missing.

### 24 December 2026: Who proposes the positions

The About and Methodology pages said that no software classifies positions and that every judgment was Walker Robinson's own. That was wrong. AI tools find the statements, propose a position for each country and draft the text, and he approves or changes each position. Both pages now say so. No country's position changed. [The fix](https://github.com/wrobinson127/machine-politics/pull/42)

### Fixed when this list went up: Two claims on the Methodology page

The Methodology page said the site had read every country's own statements. When it first said so, on 19 October, nine countries' pages said theirs had not been read. Four still did when this was fixed: Czechia, Estonia, Latvia and Poland. Some other statements could not be opened. The page also said every signing list had an archived copy. From 23 December one did not, the list of countries that first sponsored that month's UN resolution. The page now names those four countries and that list, and it lists every country whose position rests only on papers written with others. [The fix](https://github.com/wrobinson127/machine-politics/pull/40)

### 23 December 2026: Notes published without approval

The About page said a person reads and approves every sentence of analysis before it goes live. Nine background notes on military policy, on the pages for France, the United Kingdom and the United States, had been online since launch without being marked as approved. They were taken down for that reason, not because a mistake was found in them, and the check that blocks unapproved text now covers notes like these. [The nine notes and the fix](https://github.com/wrobinson127/machine-politics/pull/37)

### 23 December 2026: A label that said too much about what countries signed

Every country's page has a column listing the UN resolutions it co-sponsored and the joint papers and statements it put its name to. The site described all of them as "seeking a binding instrument". Some do not. One is a 2025 paper, written by the United States, Japan and others, that never says what kind of agreement it wants. The label now only says what the list contains. [The fix](https://github.com/wrobinson127/machine-politics/pull/37)

### 23 December 2026: Marks in the wrong place on timelines

Each country's page has a timeline of its votes, papers and statements. The line ended at June 2026, so a statement from September, say, was drawn as if it came from June. By the time it was fixed, that affected 30 countries' pages. The dates in the labels were right. The timeline now runs to the end of 2026. [The fix](https://github.com/wrobinson127/machine-politics/pull/37)

### 23 December 2026: Two dead links

The links to the official lists of who joined two pledges on military AI, the US Political Declaration and the 2023 REAIM Call to Action, had stopped working, because both pages had moved. They now go to the new addresses. The names on the lists are the same. [The fix](https://github.com/wrobinson127/machine-politics/pull/37)

### 22 December 2026: Norway

The site said Norway wanted a treaty but had not said the treaty should ban anything. It now says Norway wants a treaty with bans, from the same date, August 2024. The site was already using the right statement and misread it. In it, Norway backs the "two-tier approach", which this site reads as banning some autonomous weapons and regulating the rest. It also quotes its own deputy minister: "A prohibition must be binding if it is to be meaningful." Norway did not change its position. [Norway's statement](https://docs-library.unoda.org/Convention_on_Certain_Conventional_Weapons_-Group_of_Governmental_Experts_on_Lethal_Autonomous_Weapons_Systems_%282024%29/2024-08-26_Norway_CCW_GGE_LAWS_2nd_session_general_statement.pdf), [the fix](https://github.com/wrobinson127/machine-politics/pull/36)

### 22 December 2026: Japan

The site said Japan's position was unclear. It had read only papers Japan wrote with other countries, not Japan's own statements. In May 2024 Japan told the UN that "what is required in the outcome is not legal bindingness, but rather effective rules." So the site now says that since then Japan has wanted new rules, but not a treaty. [Japan's submission](https://docs-library.unoda.org/General_Assembly_First_Committee_-Seventy-Ninth_session_%282024%29/78-241-Japan-EN.pdf), [the fix](https://github.com/wrobinson127/machine-politics/pull/36)

### 22 December 2026: A date that made the positions look newer than they were

By December every page said "Updated through 2026-11-20", and notes under some charts said that about the positions themselves. But 20 November was only the date of the latest conference news on the site. The last full review of positions was on 19 October. The site now gives the two dates separately. [The fix](https://github.com/wrobinson127/machine-politics/pull/35)

### 17 December 2026: Not every source is quoted

The site said every position links to a quoted source. Some documents have no English text, so the site describes them instead of quoting them. It now says "a dated source". [The fix](https://github.com/wrobinson127/machine-politics/pull/34)

### 4 December 2026: What the Review Conference adopted

For about 20 minutes, the conference page said the November conference on conventional weapons in Geneva had adopted its final declaration. It adopted only one part of it, section III. There was no consensus on the preamble or the declaratory part. [The final document, paragraph 17](https://docs-library.unoda.org/Convention_on_Certain_Conventional_Weapons_-SeventhReview_Conference_%282026%29/CCW-CONF.VII-CRP.1-Rev.3.pdf), [the fix](https://github.com/wrobinson127/machine-politics/pull/30)

### 19 October 2026: Brunei, Cameroon, Slovenia and Zimbabwe

That evening the site added its reviews of 150 countries at once. These four were wrong for about an hour and a half. [What changed and why](https://github.com/wrobinson127/machine-politics/pull/15)

- **Brunei:** the site said it wants a treaty with bans. Brunei took note of the UN Secretary-General's call for one, but did not say it wants one. Changed to unclear.
- **Cameroon:** the site said "Keep it in Geneva", its label for countries that back the existing talks there without saying what should come out of them. But in 2025 Cameroon had called for an immediate moratorium, which points toward a ban. Changed to unclear, from 28 October 2025.
- **Slovenia:** the site also said "Keep it in Geneva". But Slovenia had raised the idea of a new international agreement, without saying what kind. Changed to unclear. In a November 2026 paper Slovenia asked for binding rules, and its page now says so.
- **Zimbabwe:** the site said it had wanted a treaty with bans since November 2015. In 2015 it called for a ban but did not say the ban should be a treaty. It asked for a treaty on 14 October 2024, so its position now starts there.

### 19 October 2026: Sentences the sources did not support

The pages for the Dominican Republic, Fiji, Ghana, Nicaragua, and Trinidad and Tobago each said something their listed sources did not show. Those sentences were removed. Spain's page ran together two statements made in Spanish about what the Geneva talks should produce. It now says that Spain named a legally binding instrument in 2023 and a legal instrument in 2024. No position changed. [Each sentence](https://github.com/wrobinson127/machine-politics/pull/15)

### 19 October 2026: A chart on pages where it did not belong

Each country's page had a chart lining up the countries by position, with a heading that said this country was one of them. That was untrue for countries whose position was unclear, not stated or not yet reviewed. When it was fixed, that was 113 pages, and they no longer show the chart. [The fix](https://github.com/wrobinson127/machine-politics/pull/14)

### 19 October 2026: Eight start dates that were too late

The site said Argentina, Costa Rica, Ecuador, El Salvador, Panama, the Philippines, Sierra Leone and Uruguay had wanted a treaty with bans since August 2022. They had already asked for one in a joint paper dated 27 September 2021, so their positions now start there. [The 2021 paper](https://documents.un.org/api/symbol/access?s=CCW/GGE.1/2021/WP.7&l=E), [the fix](https://github.com/wrobinson127/machine-politics/pull/13)

### 19 October 2026: Weak evidence for the 2023 US position

The site said that in 2023 the United States wanted new rules, not a treaty, but the quote it gave did not mention a treaty. The site added one that does. On 1 November 2023 the US delegate told a UN committee that "the time is not right to begin negotiating a legally binding instrument". The position did not change. [The UN record](https://documents.un.org/api/symbol/access?s=A/C.1/78/PV.28&l=E), [the fix](https://github.com/wrobinson127/machine-politics/pull/7)

### 19 October 2026: Garbled resolution numbers

All 193 country pages garbled the numbers of the three UN resolutions. A/RES/78/241, for example, appeared as "A/RES/A/RES/78/241". [The fix](https://github.com/wrobinson127/machine-politics/pull/6)

### 19 October 2026: Missing archived copies

The Methodology page said every policy document and signing list had an archived copy. Nine did not. Copies were added for all nine. [The fix](https://github.com/wrobinson127/machine-politics/pull/4)

## Before the site went live

The United States page mentions an earlier reading that had the US opposing any new rules. That was a draft from July 2026, never on the live site. The US statement explaining its 2025 vote showed it wanted the work kept in Geneva and had not said it opposed a future treaty, so the reading was changed before launch. Until 22 December the United States page sent readers here for the details, and they were not here. [The US statement](https://geneva.usmission.gov/2025/11/04/80th-session-of-the-united-nations-general-assembly-first-committee-cluster-4-conventional-weapons/)

## How corrections work

When the site misreads a country, that country's page gets the right reading and the old one is recorded here. When a country changes its position, its page shows both the old position and the new one.

## Report a mistake

If a quote is wrong, a date is off, a link is dead, or you read a position differently, [open an issue on GitHub](https://github.com/wrobinson127/machine-politics/issues). Say which page it is and which source you are reading. Disagreements get answered there in public, whether or not the position changes.
