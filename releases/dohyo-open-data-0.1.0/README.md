# Dohyo Data open sumo results, release 0.1.0

An independent, source-cited record of sumo competition results: tournaments in the United States (from 1980, most
since the late 1990s), international championships, and the Sumo Championship League. Compiled by Dohyo Data (dohyodata.com), which is not
affiliated with any federation or league.

**331 tournaments, 10479 bouts, 5127 placings, 2625 athletes, 1104 sources.** Release date 2026-11-29.

**Licence.** The data are licensed under the Creative Commons Attribution 4.0 International licence (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). Credit "Dohyo Data (dohyodata.com), open sumo results, release 0.1.0"; where you republish a substantial part of one source's records, credit that source too (the sources table names each publisher). The validator, validate_release.py, is MIT-licensed.

## What is in it

| File | What |
|---|---|
| `csv/*.csv` | The tables, one CSV each (UTF-8, header row, RFC 4180). The canonical format. |
| `jsonl/*.jsonl` | The same tables as JSON Lines. |
| `dohyo.sqlite` | The same tables in one SQLite database with keys and indexes. |
| `datapackage.json` | Frictionless Data Package: every table's schema, types, constraints and keys. |
| `DATA_DICTIONARY.md` | Every field explained, and the verification vocabulary. |
| `COVERAGE.md`, `coverage.json` | How complete the record is, and what the archive holds that this release does not. |
| `CHANGELOG.md` | What changed since the last release, including retired and merged ids. |
| `validate_release.py` | Re-checks everything: checksums, schema, keys, logic and release rules (Python 3, no dependencies). |
| `MANIFEST.json`, `SHA256SUMS` | Every file with its size and SHA-256. |

The tables: `tournaments` (one row per real event), `divisions`, `bouts`, `placings`, `athletes`, `athlete_names`
(other spellings), `organizations`, `sources` (every document cited) and `id_history` (retired ids).

## How to read it

- **Every row cites its source.** `bouts.source_id` and `placings.source_id` point to `sources`, which gives the
  URL (often a Wayback Machine capture, with the original address), the publisher and, where Dohyo Data holds a copy,
  its SHA-256. `source_locator` says where in the document.
- **Verification is explicit.** `verification_status` is `verified`, `partially_verified`, `inferred`, `conflicting`
  or `unknown`; `evidence_type` gives the finer reason. See DATA_DICTIONARY.md.
- **Completeness is never assumed.** `tournaments.completeness` and `divisions.completeness` are
  `complete` only where a researched total of the bouts fought is matched by the record. A bracket that closes on the released bouts is noted (`bracket_closes`) as evidence, not proof. Few tournaments are complete: most hold
  placings only, or some of the bouts. Read the record as what survives, not as everything that happened.
- **Unknown is empty.** A missing date, country or round is an empty cell, never a guess. Dates carry their
  precision (`date_precision`).
- **Identities are conservative.** One athlete id is one full name the archive treats as one person; names known only
  within one event are `event_scoped` and may duplicate a real person. Open questions are in `identity_flags`.
- **A separate, unverified set.** `commentary_bouts` holds bouts read by AI from event recordings
  (machine transcripts of the commentary, or for some rows the uploader's video description). Names are as the
  extraction gave them, often expanded to a wrestler's usual full name, which can be wrong; they carry no athlete id,
  and these bouts are counted nowhere else. Each row links to the second of the recording: check it there. In an independent check of 20 rows against their recordings, 2 named the wrong winner; where an official record existed to compare against, 3 of 9 winners agreed: use
  these as leads, not as results.
- **Ids are stable** from the first release on (release candidates may still change them). An id never changes
  meaning and is never reused; one that leaves the release, or is merged into another, is listed in `id_history`.
- **How the records were entered.** Most were transcribed from their documents by AI agents, each row quoted from the
  document and checked against it (`entry_method = transcribed`); the rest were parsed by code from structured records
  or entered by hand. Independent, seeded audits of released records against their archived sources found 1 error in 71 (release candidate 0.1.0-rc1: a wrong given name; 1.4%, 95% interval 0.2-7.6%) and 1 in 60 (0.1.0-rc2: a placing filed under the wrong one of two championships held together; 1.7%, 95% interval 0.3-8.9%). Both errors are corrected.

## Quick start

```python
import csv
bouts = list(csv.DictReader(open("csv/bouts.csv", encoding="utf-8")))
```

```python
import pandas as pd
bouts = pd.read_csv("csv/bouts.csv", dtype=str, keep_default_na=False)
```

```sql
-- sqlite3 dohyo.sqlite
SELECT t.name, t.start_date, w.name AS winner, COUNT(*) AS wins
FROM bouts b JOIN tournaments t USING (tournament_id) JOIN athletes w ON w.athlete_id = b.winner_id
GROUP BY t.tournament_id, w.athlete_id ORDER BY wins DESC LIMIT 10;
```

## What is not in it

Withheld on purpose, and counted in COVERAGE.md: results from youth divisions and youth tournaments, and, in adult
divisions, of anyone who may have been under 18 at the time; team-versus-team rows; private promotions'
records; bouts read by hand off recordings without kept timestamps; bouts the cited page does not itself list; and
results from publishers not cleared for redistribution (social media, file-sharing copies, unidentified hosts).
Machine-transcript bouts are not in the main tables; they are in the separate, unverified `commentary_bouts`. People appear by name and the country they entered under only: no ages, birth dates, weights of
amateurs, hometowns, photos or contact details.

## Versioning

`MAJOR.MINOR.PATCH`. MAJOR: a schema change that breaks readers. MINOR: new records or fields. PATCH: corrections.
Ids are stable from the first public release (0.1.0) on: an id never changes meaning and is never reused, and one
that is retired or merged is listed in `id_history`. Release candidates before 0.1.0 may renumber. Each release is
immutable; `CHANGELOG.md` lists what changed.

## Corrections

Results are only as good as their sources. To report an error or add a missing record, see the correction process
in the project's public repository (to be published with the first release). Submissions are checked against a
source before anything changes, and every change is recorded in the changelog.

## Citation

See `CITATION.cff`.
