# Dohyo Data: open sumo results

An independent, source-cited record of sumo competition results: United States tournaments from 1980 on (most since
the late 1990s), international championships, and the Sumo Championship League. Every bout and placing names the
document it comes from; every gap is counted rather than hidden.

**Current release: 0.1.1** (`releases/dohyo-open-data-0.1.1/`): 337 tournaments, 10,395 bouts, 5,053 placings and
2,618 athletes from 1,103 cited sources, plus 6,874 unverified commentary bouts. It corrects 0.1.0 (its CHANGELOG.md
and COVERAGE.md list what changed and the known issues); 0.1.0 stays in `releases/` unchanged.

**Licences.** The data are CC BY 4.0 (LICENSE-DATA): credit "Dohyo Data (dohyodata.com)" and, where you republish a
substantial part of one source's records, that source (docs/ATTRIBUTION.md). The code in tools/ is MIT (LICENSE-CODE).

## Get the data

Each release is a self-contained folder (and a Zenodo deposit with a DOI, once its GitHub release is made):

| File | What |
|---|---|
| `csv/*.csv` | The tables (UTF-8, RFC 4180). Canonical. |
| `jsonl/*.jsonl` | The same tables as JSON Lines. |
| `dohyo.sqlite` | The same tables in one SQLite database with keys and indexes. |
| `datapackage.json` | Frictionless Data Package: schemas, types, constraints, keys. |
| `DATA_DICTIONARY.md` | Every field, and what `verified`, `inferred` and the other statuses mean. |
| `COVERAGE.md` | How complete the record is, and what is withheld and why. |
| `MANIFEST.json`, `SHA256SUMS` | Every file with its SHA-256. |

Releases are in `releases/`. Check any copy with `python tools/validate_release.py <release folder>`
(Python 3, no dependencies): it verifies the checksums, the schema, every key, the counts and the release rules.
Add `--sums <SHA256SUMS>` with the checksum list from the GitHub release or the Zenodo deposit to confirm the copy is
the published one. `tools/` holds the current validator; each release folder keeps the copy it shipped with.
Its tests: `python -m unittest discover -s tests`.

## What it is and is not

- **Tables:** tournaments, divisions, bouts, placings, athletes (with other spellings), organizations, sources, and
  retired ids.
- **Every row is cited.** Sources carry a URL (often an Internet Archive capture, with the original address) and,
  where Dohyo Data holds a copy, its SHA-256.
- **Statuses are explicit.** Each bout and placing is `verified`, `partially_verified`, `inferred`, `conflicting`
  or `unknown`, with the evidence type it rests on.
- **Completeness is never assumed.** A tournament is `complete` only where a researched total of the bouts fought is
  matched by the record. A bracket that closes on the released bouts is noted (`bracket_closes`) as evidence, not
  proof. Few are complete: most hold placings only, or some of the bouts. The record is what survives, not everything
  that happened.
- **Withheld on purpose, and counted:** youth events, and anyone who may have been under 18 in adult events, results from publishers not
  cleared for redistribution, bouts the cited page does not list, and private records.
- **A separate, unverified set** of bouts read by AI from commentary recordings (`commentary_bouts`): names as the
  extraction gave them, no athlete ids, each linked to the second of the video. Leads, not results. See `docs/METHODOLOGY.md`.
- **How it was compiled:** most records were transcribed from their documents by AI agents, each row quoted and
  checked against its document; an independent audit of a seeded sample is published with each release.
- **People:** a name, other spellings, and the country entered under. Nothing else.

## Corrections and missing records

Open an issue with the **Correction** or **Missing record** form. Every change needs a source; submissions are
treated as unverified until checked against it, and every accepted change is listed in the next release's changelog.
To have your own results removed, use the **Removal request** form (see `docs/PRIVACY.md`).

## Citing

See `CITATION.cff`. Please also credit the original sources listed in `docs/ATTRIBUTION.md`.

Dohyo Data is independent and unofficial. It is not affiliated with any federation, league or platform.
