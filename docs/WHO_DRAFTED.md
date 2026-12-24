# Who proposed the positions

Traced on 24 December 2026, for the 192 countries that the site has reviewed. Iceland is not counted, because its draft position is not published.

AI tools (Claude) proposed the first position for all 192. Every one of those first drafts entered the repository marked `approved: false`, in a commit that names Claude as co-author.

## Counts, by the position shown today

| Who proposed it | Countries |
|---|---|
| Proposed by AI, and approved by Walker Robinson | 182 |
| Proposed by AI, with no written approval found | 2 |
| Proposed by AI, then changed by Walker Robinson | 8 |
| Chosen by Walker Robinson before AI proposed one | 0 found |
| Can't tell who proposed it | 0 |

Of the 184 in the first two rows, 173 are the first position that the tools proposed. The other 11 are later proposals, also by the tools: the Bahamas, Belgium, Brunei, Cameroon, Indonesia, Japan, Liberia, Maldives, Norway, Slovenia and the United States.

**No written approval found:** Brunei and Cameroon. On 19 October 2026 an AI audit proposed a new position for each. Pull request 15 said that it needed Walker's OK before it merged. It merged ten minutes later, but no written OK is in the repository.

**Changed by Walker:** Australia, Canada, Czechia, Estonia, Latvia, Lithuania, Poland and the Republic of Korea. The tools proposed "Keep it in Geneva" and noted "Wants a treaty, terms open" as the other choice. On 24 August 2026 he rejected both and ruled "Unclear or shifting". The records do not show who first suggested that. Japan was in the same ruling, but it now has a later position that the tools proposed and he approved.

## When the first drafts were made

| Date | Countries | Commit |
|---|---|---|
| 16 July 2026 | 3 | `67ae32a5` |
| 17 July 2026 | 10 | `92b2e68e` |
| 22 July 2026 | 11 | `9b78d097` |
| 24 August 2026 | 9 | `bcdf1a5b` |
| 19 October 2026 | 159 | `39c39163`, `1884bf79` and seven commits for one country each |

Walker approved 150 of the October drafts together on 19 October 2026, the day on which they were drafted (`6896b9d6`).

## What this record cannot show

- It shows approvals. It does not show how much of the evidence Walker read before each one.
- AI tools wrote most of the notes that record his rulings.
- The dates of commits do not show what was discussed before them.

## How it was traced

Every version of each file in `content/states/` was read from git. For each version, the trace compared the position and its `approved` mark with the version before. The commit messages, the notes in the country files, the pull requests and the project's private working notes supplied the reasons. The private notes also show that the tools recommended the current position of the United States before Walker approved it.
