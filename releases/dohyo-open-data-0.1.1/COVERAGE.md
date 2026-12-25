# Coverage

Release 0.1.1. What is in it, what is not, and how complete it is. Machine-readable: `coverage.json`.

## In this release

| Table | Rows |
|---|---|
| athletes | 2618 |
| athlete_names | 841 |
| organizations | 7 |
| tournaments | 337 |
| divisions | 1970 |
| sources | 1103 |
| bouts | 10395 |
| placings | 5053 |
| commentary_bouts | 6874 |
| id_history | 556 |

## How complete the tournaments are

A tournament or division is `complete` only when a researched total of the bouts fought there is matched by the record. A bracket that closes on the released bouts (a final between the recorded medallists, every other entrant beaten, every placed wrestler present) is recorded as `bracket_closes`: evidence of completeness, not proof, since pools or a round robin may hold bouts the record lacks. `partial` is shown to be missing something (including records this release withholds); `placings_only` holds placings and no bouts; `unverified` is everything else. Read `unverified` as 'possibly incomplete'.

| Decade | complete | partial | placings_only | unverified |
|---|---|---|---|---|
| 1980s | 0 | 0 | 1 | 0 |
| 1990s | 0 | 0 | 13 | 4 |
| 2000s | 0 | 21 | 46 | 30 |
| 2010s | 0 | 13 | 36 | 30 |
| 2020s | 0 | 41 | 55 | 46 |
| undated | 0 | 0 | 0 | 1 |

## Verification

| Status | Bouts | Placings |
|---|---|---|
| verified | 8772 | 4146 |
| partially_verified | 555 | 874 |
| inferred | 1064 | 0 |
| conflicting | 4 | 33 |
| unknown | 0 | 0 |

Every released bout (10395) and placing (5053) cites a source. Of 1103 sources, 1103 have a public URL and 1038 an archived copy whose SHA-256 is given.

Cross-source duplicates merged: 5 bouts, 1327 placings. Bouts upgraded by an independent second source: 5. Conflicts kept and flagged: 17.

## Not in this release

The archive holds more than this release. These records are withheld under the release policy (release policy 2026-12-24.1); they are counted here so the gaps are visible. Nothing is withheld silently.

| Rule | Bouts | Placings | Why |
|---|---|---|---|
| `identity_unresolved` | 99 | 0 | Bouts the source files under one competitor id shared by two entrants (relatives of one surname, say), where no document shows which of them fought. |
| `machine_extracted` | 7746 | 0 | Bouts read by AI from event recordings: not in the main tables; released separately as unverified commentary_bouts (names as the extraction gave them, no athlete ids). |
| `minor_athlete` | 2364 | 560 | Results in adult divisions of anyone who may have been under 18 on the day (by stated ages and birth dates, birth years, the youngest age of any youth class they entered, the minors list and look-alike names). |
| `minor_eligible_division` | 99 | 0 | Adult classes open to 16- and 17-year-olds by their own rules. |
| `no_attributable_source` | 0 | 3 | Records that cannot be traced to a publicly reachable source. |
| `not_in_cited_source` | 77 | 0 | Bouts the cited page does not itself list (for example pool bouts of a league night whose results page gives only each wrestler's pool record). |
| `private_communication` | 1 | 0 | Results whose only source is a private communication. |
| `private_source` | 165 | 0 | Records held privately and never published. |
| `recording_derived` | 87 | 0 | Bouts read from event recordings, held until each is checked by hand against its timestamp. |
| `source_not_cleared` | 91 | 12 | Results whose source has not been cleared for redistribution (social media, file-sharing copies, unidentified publishers, private promotions); video recordings are cited only by the separate commentary_bouts. |
| `team_result` | 102 | 195 | Team-versus-team rows (individual bouts inside a team match are released). |
| `youth_division` | 1694 | 843 | Results from youth divisions (junior, youth, cadet, kids, U18 and younger). |
| `youth_tournament` | 0 | 11 | Every result of a tournament whose name reads as a youth event (junior, youth, cadet, U18 and younger). |

## Unverified commentary bouts

6874 bouts read by AI from event recordings (machine transcripts of the commentary, or the uploader's video description) are released separately in `commentary_bouts`, each with a link to the second of the recording, with names as the extraction gave them and no athlete ids. They are not counted in the tables above. In an independent check of 20 rows against their recordings, 2 named the wrong winner; where an official record existed to compare against, 3 of 9 winners agreed. Youth events, the under-18 rule and private promotions apply to them as to everything else, and bouts the main tables already hold are left out.

Restricted sources:

- **sumocup** (released): (Released: credited in ATTRIBUTION.md.)
- **smoothcomp** (released): (Released: credited in ATTRIBUTION.md.)

## Known issues

- **Weight-class labels contradicted by their entrants** (T00340, T00341, T00342, T00343, T00344): the source's class labels do not fit who wrestled in them (wrestlers who weigh in at 115 kg that year appear in its lightest classes). No organiser protocol is held to correct them, so these divisions keep the source's label, marked as such, and publish `weight_class` `unknown` with no limit.
- **One competitor id for two entrants**: in some draws the results platform files the bouts of two entrants (relatives of one surname, or an entrant of the other sex) under one competitor id. Where a protocol, bracket or report shows who fought, the bout is credited to that person; the other 99 bouts are withheld (`identity_unresolved` above) and the people concerned carry an `identity_flags` entry.
- **Places that contradict a round robin** (4): a complete round robin whose published places rank a wrestler with fewer wins above one with more. The places are kept as published and marked `conflicting`, and the division is `partial`.

## Conflicts

Records where sources disagree. All are kept and marked `conflicting`. Where the two names may be one person under two spellings, the conflict is probably an identity question rather than a disagreement about the result.

| Tournament | What | Division |
|---|---|---|
| T00164 | first place given to Mahshid Tarazi and Mahshid Tarazizadeh and Tarazizadeh | women's heavyweight |
| T00165 | first place given to Mahshid Tarazi and Mahshid Tarazizadeh (possibly one person) | women's heavyweight |
| T00182 | Danna Engelberg placed 1 and 2 | women's heavyweight |
| T00182 | first place given to Danna Engelberg and Mariah Holmes | women's heavyweight |
| T00182 | Mariah Holmes placed 1 and 2 | women's open weight |
| T00182 | first place given to Danna Engelberg and Mariah Holmes | women's open weight |
| T00194 | Rocky Malphurs placed 2 and 3 | men's light heavyweight |
| T00194 | Ryan White placed 2 and 3 | men's light heavyweight |
| T00211 | first place given to Al Alexander and Al Short (possibly one person) | men's lightweight |
| T00213 | Angel De La Torre placed 2 and 3 | men's open weight |
| T00213 | Edobor Konyeha placed 2 and 3 | men's open weight |
| T00242 | Ailleen West placed 2 with 0 wins, above Catelin Jones placed 3 with 1 wins, in a complete round robin | women's middleweight |
| T00242 | Katie Hardeman placed 2 with 0 wins, above Leah Mancillas placed 3 with 1 wins, in a complete round robin | women's light heavyweight |
| T00309 | first place given to ANNA ZHIGALOVA and OLESYA KOVALENKO | women's unnamed division |
| T00309 | first place given to VOLODYMYR DRAPAKA and Vladimir Drapaka (possibly one person) | men's unnamed division |
| T00326 | Svetlana Petrova placed 1 with 2 wins, above Kseniia Danilina placed 3 with 3 wins, in a complete round robin | women's open weight |
| T00330 | Matis Gustavsen placed 2 with 0 wins, above Lance Wicks placed 3 with 1 wins, in a complete round robin | Senior Male Individual 92 |
