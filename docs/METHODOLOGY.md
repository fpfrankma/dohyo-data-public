# Methodology

How the record is compiled, checked and released. The data dictionary in each release defines every field; this
document explains the decisions behind them, including their limits.

## Sources

Results come from the documents that recorded them: organisers' and federations' official results (PDF protocols,
results pages, results books), federations' compiled medalists records, newsletters, press reports and club pages.
Each source is archived when it is collected, with its address and the time it was taken. A release cites each one
by its public URL (an Internet Archive capture where the original is gone), its publisher, and the SHA-256 of the
archived copy where one is held.

A record is released only if its source's publisher has been **cleared** for redistribution with attribution (listed
in ATTRIBUTION.md and in each release's `datapackage.json`). Results that rest only on social media, file-sharing copies,
unidentified hosts or private promotions are withheld and counted, not released. Video recordings are cited only by
the separate, unverified `commentary_bouts` table (below).

## From documents to records

Structured sources (results tables, compiled medalists records) are parsed by code. Most other records were
**transcribed from their documents by AI agents**: each extracted row carries the passage it was read from, quoted, and
the quote is checked against the document. Each record's `entry_method` says which: `parsed`, `transcribed` or
`entered_by_hand`. Each placing's `entry_method` follows the family of record it came from. Independent, seeded audits of released records against their archived sources found 1 error in 71 (release candidate 0.1.0-rc1: a wrong given name; 1.4%, 95% interval 0.2-7.6%) and 1 in 60 (0.1.0-rc2: a placing filed under the wrong one of two championships held together; 1.7%, 95% interval 0.3-8.9%). Both errors are corrected. Audits are
repeated on every release.

Where a published pool or results table leaves only one possible outcome for a bout that the document does not list,
the bout is recorded as `inferred`, never as stated. Bouts that the cited document does not list at all (for example
pool bouts typed in the room, or read off a stream) are not released.

Bouts read by AI from event recordings (machine transcripts of the commentary, or for some rows the uploader's
video description) are released only in a separate, clearly unverified table (`commentary_bouts`), each with a link to
the second of the recording and counted nowhere else. Names are as the AI extraction gave them, often expanded to a
wrestler's usual full name, which can be wrong; they carry no athlete id. In an independent check of 20 rows against their recordings, 2 named the wrong winner; where an official record existed to compare against, 3 of 9 winners agreed. Bouts read by hand off recordings are withheld until each is checked against its timestamp.

## One tournament, several records

The same event is often recorded several times: a federation's medalists list, a results sheet, a newsletter report.
Records are joined into one tournament only on a strong match: a curated crosswalk of US events against the national
federation's calendar, or the same event with shared medallists (a likely match joins when at least three placings
and 80% of the smaller record are the same, or when every placing it holds is in the matched event). Likely matches
that fall short are not joined: they appear as `possible_duplicate_of`, and some duplicate tournament rows remain in
this release until they are reviewed. Two championships held at one event (the 2023 US Nationals and North American
Championship) are two tournaments, each pointing at the other.

## Duplicates and conflicts across sources

Within a tournament, sources are taken best evidence first. For each pair of wrestlers the record keeps as many bouts
as the single source that holds the most. A copy from another publisher that names the same winner corroborates the
kept bout (and lifts a single secondary source to `verified`); one that names the other winner marks it `conflicting`.
Placings work the same way: the same wrestler and place twice is one placing; one wrestler at two places, or two
different first places in one division, are kept and marked `conflicting`, and listed in COVERAGE.md. So are the
places of a complete round robin that rank a wrestler with fewer wins above one with more: the bouts and the published
places cannot both be right, and the division is `partial`.

## Identity

An athlete id is one full name the record treats as one person, after curated merges of spelling variants. Merges are
curated from evidence, but not every merge has been reviewed by a person, and open questions remain (a name seen with
two countries, an uncertain spelling, a record that may join two people): they are listed in `identity_flags`. People
known only by a first name within one event are `event_scoped`. When a merge is corrected, the retired id is listed in
`id_history` with its replacement. Where a results platform files the bouts of two entrants under one competitor id
(relatives of one surname, say), a bout is credited to a person only when a protocol, the bracket or a report shows
who wrestled it; the rest are withheld and the people concerned are flagged.

## Completeness

A tournament or division is `complete` only when a researched total of the bouts fought there is matched by the
record. A bracket that closes on the released bouts (a final between the recorded medallists, every other entrant
beaten, every placed wrestler present) is recorded as `bracket_closes`, which is evidence of completeness and not
proof: pools or a round robin may hold bouts the record lacks. Divisions are `partial` when shown to be missing
something (including records the release withholds), `placings_only` when only placings are held, and `unverified`
otherwise. Read `unverified` as "possibly incomplete".

## What is withheld

| Withheld | Why |
|---|---|
| Youth divisions and youth tournaments (junior, youth, cadet, kids, U18 and younger, in the sources' languages) | Results of youth events are not published. Adult classes open to 16- and 17-year-olds by their own rules are withheld too. U21 and U23 classes are released. |
| In adult divisions, results of anyone who may have been under 18 on the day: judged from ages and birth dates stated in the cited documents, birth years, a known date of turning 18, and the youngest age any youth class they entered admits (and any birth years the class name prints); look-alike identities of such a person (same surname and first name or initial, or a lone first name within two years), unless the look-alike was competing before that person could have been born | Minors' results are not published. If you know of a result that should not be here, tell us privately (PRIVACY.md). |
| Results from publishers not cleared for redistribution | See Sources. |
| Bouts read by hand off recordings without kept timestamps; bouts the cited document does not list (machine-transcript bouts are in the separate unverified table instead) | Not verifiable from the citation. |
| Private promotions' records; results whose only source is a private communication | Not ours to publish. |
| Records that fail a structural check | Unreliable. |

Every withheld record is counted in each release's `COVERAGE.md`, by rule.

## Release checks

Each release is generated by code from the archive and is byte-reproducible. A standalone validator, shipped as
`tools/validate_release.py`, checks: every file's checksum and that every file present is listed; each table against
its schema, keys and references; that the JSON Lines files and the SQLite database hold exactly the CSVs' contents;
the logic of every bout and the count columns; that no division or tournament name reads as an age group; that every
source has a public URL on a cleared host; that no name carries dates or digits; that no withheld evidence type
appears; and that no cell or document carries contact details or internal references. Since 0.1.1 it also checks
that records do not contradict each other: a US-state location carries the US country code; one source never gives
one wrestler two places in a division; a tournament's sources come from one event; nobody wrestles in a men's and a
women's division of one tournament; one podium is not published as two divisions; a source label is not split across
divisions or filed under another championship; and a division's champion, and a complete round robin's places,
agree with its bouts. It cannot check that a record is true: that is what the source citation and the audits are
for.

## Maintenance

New results are collected by scheduled, deterministic jobs (the Sumo Championship League's results and roster, watched
federation pages), checked by the same tests, and published only within limits a person has set; anything ambiguous
goes to a review queue. Quality checks run daily; their findings feed the next release.
