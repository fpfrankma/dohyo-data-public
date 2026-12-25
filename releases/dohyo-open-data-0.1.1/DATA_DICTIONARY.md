# Data dictionary

Release 0.1.1. Generated from the schema (`datapackage.json` holds the same definitions in machine-readable form). Empty CSV cells mean unknown or none; nothing is guessed to fill them.

## Verification status

| Value | Meaning |
|---|---|
| `verified` | From a primary record (the organiser's or federation's official results document, results page, results book or compiled medalists record), or a secondary report that a second source from another publisher agrees with. |
| `partially_verified` | From one secondary source only (a press report, newsletter, blog or club page). The source supports the record; nothing from another publisher confirms it. |
| `inferred` | Not stated bout by bout in any source, but forced by one: the only outcome consistent with a published pool or results table (each wrestler's wins and losses). |
| `conflicting` | Sources disagree about the winner. The record keeps the best-ranked source's version; the other is listed in COVERAGE.md. |
| `unknown` | The evidence level is not classified. Treat as unverified. |

## Evidence types

`evidence_type` is the archive's own, finer label for what a record rests on; `source_class` and `verification_status` follow from it (and from corroboration).

| evidence_type | What it is | source_class | default status |
|---|---|---|---|
| `bracket` | the event's bracket or match list on its results platform | `primary_record` | `verified` |
| `official` | the organiser's official results | `primary_record` | `verified` |
| `results_pdf` | a published results document (PDF) | `primary_record` | `verified` |
| `results_book` | a games' official results book | `primary_record` | `verified` |
| `results_page` | a published results web page | `primary_record` | `verified` |
| `compiled_record` | a federation's compiled medalists record (USSF) | `federation_record` | `verified` |
| `verified_placing` | a placing checked against its published source | `secondary_report` | `partially_verified` |
| `federation_page` | a federation web page | `federation_publication` | `verified` |
| `federation_newsletter` | a federation newsletter | `federation_publication` | `verified` |
| `pool_determined` | a pool table that states the result | `derived_from_primary` | `inferred` |
| `pool_forced` | a pool table from which the result follows | `derived_from_primary` | `inferred` |
| `table_forced` | a results table from which the result follows | `derived_from_primary` | `inferred` |
| `video` | an event recording, checked by hand | `recording_checked_by_hand` | `partially_verified` |
| `press` | a press report | `secondary_report` | `partially_verified` |
| `blog` | a blog report | `secondary_report` | `partially_verified` |
| `club_page` | a club's web page | `secondary_report` | `partially_verified` |
| `federation_social` | a federation's social-media post | `secondary_report` | `partially_verified` |

## athletes

One row per person with at least one released result.

Primary key: `athlete_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `athlete_id` | string | yes | Stable public id (A + 6 digits). Never reused. |
| `name` | string | yes | Display name, as the best source spells it. |
| `identity_status` | string | yes | resolved: a full name the archive treats as one person. single_name: the sources give one name only. event_scoped: known only within one tournament (a recording that names a first name); the same person may appear under another id. Values: `resolved`, `single_name`, `event_scoped`. |
| `identity_flags` | list |  | Open identity questions (e.g. one name seen with two countries). Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |
| `countries` | list |  | Countries entered under, ISO 3166-1 alpha-2 (UK home nations as ISO 3166-2: GB-ENG, GB-SCT, GB-WLS, GB-NIR). Empty when no source says. Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |
| `first_year` | integer |  | Year of the earliest released result. |
| `last_year` | integer |  | Year of the latest released result. |
| `bout_count` | integer | yes | Released bouts. |
| `placing_count` | integer | yes | Released placings. |
| `scl_roster_slug` | string |  | Slug on the Sumo Championship League's roster (and on dohyodata.com/athletes/<slug>.html), for SCL wrestlers. |

## athlete_names

Other spellings of an athlete's name found in the sources.

Primary key: `athlete_id, name_variant`.
References: `athlete_id` -> `athletes.athlete_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `athlete_id` | string | yes | The athlete. |
| `name_variant` | string | yes | A spelling a source used. |

## organizations

Governing bodies the tournaments are attributed to.

Primary key: `organization_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `organization_id` | string | yes | Stable public id (O + 3 digits). |
| `name` | string | yes | Name. |
| `kind` | string | yes | international_federation, continental_federation, national_federation, multi_sport_body, league or promoter. |
| `website` | string |  | Official website. |

## tournaments

One row per real tournament. Several archive records of one event (a federation's medalists list, a bracket, a recording) are joined into one row.

Primary key: `tournament_id`.
References: `organization_id` -> `organizations.organization_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `tournament_id` | string | yes | Stable public id (T + 5 digits). |
| `name` | string | yes | Name. |
| `start_date` | string |  | ISO 8601 date at the precision known: YYYY-MM-DD, YYYY-MM or YYYY. |
| `date_precision` | string | yes | How much of start_date is known. Values: `day`, `month`, `year`, `unknown`. |
| `end_date` | string |  | Last day, for multi-day events (YYYY-MM-DD). |
| `location` | string |  | Venue city/region as the source gives it. |
| `country_code` | string |  | Host country, ISO 3166-1 alpha-2, when known. |
| `circuit` | string | yes | us: the American circuit; international: everything else. Values: `us`, `international`, `unknown`. |
| `level` | string |  | world, continental, national, regional or other, by who sanctioned it (see level_basis). Values: `world`, `continental`, `national`, `regional`, `other`. |
| `governing_body` | string |  | Who sanctioned it, in words (Dohyo Data's event-level standard). |
| `organization_id` | string |  | The governing body as an organization, when it is one body. |
| `level_basis` | string |  | How level and governing_body were assigned. They are inferred from the event's name, not read from a source. |
| `category` | string |  | USSF's own category (national championship, sanctioned competition), for US events matched to USSF's calendar. |
| `sanction_numbers` | list |  | USSF sanction numbers. Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |
| `possible_duplicate_of` | list |  | Other tournament rows that may be the same event (same year, the same distinctive name words), or a separate championship held at the same event and venue. Not merged: a merge needs a person's review. Treat as one event with care. Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |
| `completeness` | string | yes | What the release holds of the tournament. complete: every bout, shown by a closed bracket or a known total. partial: shown to be missing bouts or placings. placings_only: results without bouts. unverified: bouts are held but completeness cannot be established. Never 'complete' unless shown. Values: `complete`, `partial`, `placings_only`, `unverified`. |
| `completeness_basis` | string | yes | Why. |
| `bout_count` | integer | yes | Released bouts. |
| `placing_count` | integer | yes | Released placings. |
| `division_count` | integer | yes | Released divisions. |
| `records_withheld` | integer | yes | Bouts and placings the archive holds for this tournament that the release withholds (youth, minors, restricted sources, unreviewed machine extraction ...). |

## divisions

A tournament's divisions (weight class, sex, age group).

Primary key: `division_id`.
References: `tournament_id` -> `tournaments.tournament_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `division_id` | string | yes | Stable public id (D + 6 digits). |
| `tournament_id` | string | yes | The tournament. |
| `label` | string | yes | Readable label (from the parsed parts, or the source's own when unparsed). |
| `sex` | string | yes | men, women, mixed or unknown. mixed: a label naming both sexes, or one bracket with men and women in it. Values: `men`, `women`, `mixed`, `unknown`. |
| `sex_basis` | string | yes | label: the division's name says it (also when a record of unnamed sex only copies one of the named division's). inferred_from_athletes: the name does not, and every athlete in it wrestles only in that sex's divisions elsewhere. unknown: neither. |
| `age_group` | string | yes | senior, masters, grandmasters, novice or special (exhibitions, superfights). Youth divisions are not released. Values: `senior`, `masters`, `grandmasters`, `novice`, `special`. |
| `weight_class` | string | yes | The class, by its weight limit where one is known (stated in the label, or by USSF's class code), read in the event's own scheme: US events before 2019 had three classes, so their middleweight is the 115 kg / 80 kg class, as is the World Combat Games' middleweight. unknown when the label names none, or when the source's labels are known to be wrong (COVERAGE.md). Values: `lightweight`, `middleweight`, `light_heavyweight`, `heavyweight`, `featherweight`, `openweight`, `unknown`. |
| `weight_limit_kg` | integer |  | The class's limit in kg: the figure the label names (a range's upper end; pounds converted), else the limit USSF's class code stands for. Empty otherwise. |
| `weight_limit_kind` | string |  | under or over: which side of weight_limit_kg. |
| `source_labels` | list |  | The division names as the sources wrote them (empty when a source names none). Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |
| `bracket_closes` | boolean | yes | The released bouts close the bracket: a final between the recorded gold and silver medallists, every other entrant beaten at least once, every placed wrestler present. Evidence of completeness, not proof (pools or a round robin may hold bouts not in the record). |
| `completeness` | string | yes | As for tournaments, for this division alone. Values: `complete`, `partial`, `placings_only`, `unverified`. |
| `completeness_basis` | string | yes | Why. |
| `bout_count` | integer | yes | Released bouts. |
| `placing_count` | integer | yes | Released placings. |

## sources

Every document a released record cites.

Primary key: `source_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `source_id` | string | yes | Stable public id (S + 5 digits). |
| `document_type` | string | yes | results_platform, pdf_document, web_page, video, federation_record or archived_document. Values: `results_platform`, `pdf_document`, `web_page`, `video`, `federation_record`, `archived_document`. |
| `publisher` | string |  | Who published it. |
| `url` | string |  | Where to read it. Often a Wayback Machine capture. |
| `original_url` | string |  | The original address behind a Wayback capture. |
| `wayback_capture` | string |  | The capture's timestamp (YYYYMMDDhhmmss). |
| `archived_copy` | boolean | yes | Dohyo Data holds a copy of this document. |
| `archived_sha256` | string |  | SHA-256 of that copy, to check a copy you find is the same. |
| `retrieved_at` | string |  | When the copy was taken (ISO 8601). |
| `record_count` | integer | yes | Released bouts and placings citing it, as their source or as corroboration. |

## bouts

One row per bout.

Primary key: `bout_id`.
References: `tournament_id` -> `tournaments.tournament_id`; `division_id` -> `divisions.division_id`; `athlete_1_id` -> `athletes.athlete_id`; `athlete_2_id` -> `athletes.athlete_id`; `winner_id` -> `athletes.athlete_id`; `source_id` -> `sources.source_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `bout_id` | string | yes | Stable public id (B + 7 digits). |
| `tournament_id` | string | yes | The tournament. |
| `division_id` | string | yes | The division. |
| `round` | string |  | Round or match number as the source gives it (formats vary by source). |
| `athlete_1_id` | string | yes | The first-named wrestler (the source's order; not east/west). |
| `athlete_2_id` | string | yes | The second-named wrestler. |
| `winner_id` | string |  | The winner; empty for draws and bouts with no result. |
| `result` | string | yes | decided, walkover, draw or no_result. Values: `decided`, `walkover`, `draw`, `no_result`. |
| `method` | string |  | Winning technique (kimarite) or the platform's result text, as given. |
| `team_match` | boolean | yes | The bout was part of a team match. |
| `evidence_type` | string | yes | The archive's evidence level for the record (see DATA_DICTIONARY). |
| `entry_method` | string | yes | How the record was entered: parsed (read by code from a structured source: a results table, a compiled record), transcribed (read from a document by an AI agent, with the passage quoted and checked against the document) or entered_by_hand. |
| `source_class` | string | yes | What kind of source it rests on. Values: `primary_record`, `federation_record`, `federation_publication`, `derived_from_primary`, `recording_checked_by_hand`, `secondary_report`, `unclassified`. |
| `verification_status` | string | yes | verified, partially_verified, inferred, conflicting or unknown (definitions in DATA_DICTIONARY). Values: `verified`, `partially_verified`, `inferred`, `conflicting`, `unknown`. |
| `source_id` | string | yes | The source the record is taken from. |
| `source_locator` | string |  | Where in the source (match number, page anchor, time offset). |
| `corroborating_source_ids` | list |  | Other sources reporting the same bout and winner. Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |

## placings

Final places (podiums and other placings).

Primary key: `placing_id`.
References: `tournament_id` -> `tournaments.tournament_id`; `division_id` -> `divisions.division_id`; `athlete_id` -> `athletes.athlete_id`; `source_id` -> `sources.source_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `placing_id` | string | yes | Stable public id (P + 7 digits). |
| `tournament_id` | string | yes | The tournament. |
| `division_id` | string | yes | The division. |
| `athlete_id` | string | yes | The athlete. |
| `place` | integer | yes | Place (1 = winner). Shared places repeat (two bronzes are both 3). |
| `field_size` | integer |  | Entrants in the division, where the source gives it. |
| `evidence_type` | string | yes | The archive's evidence level. |
| `entry_method` | string | yes | As for bouts. |
| `source_class` | string | yes | What kind of source it rests on. Values: `primary_record`, `federation_record`, `federation_publication`, `derived_from_primary`, `recording_checked_by_hand`, `secondary_report`, `unclassified`. |
| `verification_status` | string | yes | As for bouts. Values: `verified`, `partially_verified`, `inferred`, `conflicting`, `unknown`. |
| `source_id` | string | yes | The source. |
| `source_locator` | string |  | Where in the source. |
| `corroborating_source_ids` | list |  | Other sources reporting the same placing. Several values are joined with '|' in CSV; an array in JSON Lines; JSON text in SQLite. |

## commentary_bouts

UNVERIFIED. Bouts read by AI from event recordings (machine transcripts of the commentary, or for some rows the uploader's video description). Names are as the extraction gave them, often expanded to a wrestler's usual full name, which can be wrong; they carry no athlete id, and these bouts are not counted anywhere else in the release. Each row links to the second of the recording it was read from: check it there before relying on it.

Primary key: `commentary_bout_id`.
References: `tournament_id` -> `tournaments.tournament_id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `commentary_bout_id` | string | yes | Stable public id (C + 7 digits). |
| `tournament_id` | string |  | The tournament, when the main tables hold it. |
| `event_name` | string | yes | The event, as the extraction named it. |
| `event_date` | string |  | ISO 8601 at the precision known. |
| `division` | string |  | The division, as read. |
| `round` | string |  | Round or match, as read. |
| `name_1` | string | yes | First wrestler, as the extraction gave the name (may be wrong). |
| `name_2` | string | yes | Second wrestler, as the extraction gave the name. |
| `winner` | string |  | 1 or 2: which side won, as read; empty for a draw or no result. |
| `result` | string | yes | decided, walkover, draw or no_result. Values: `decided`, `walkover`, `draw`, `no_result`. |
| `method` | string |  | Winning technique, as read. |
| `reading` | string | yes | called: the commentator names the winner. inferred: the winner is read from the context (the next round's pairing, the scoreboard call). |
| `video_url` | string | yes | The recording, at the second the bout was read from. |
| `verification_status` | string | yes | Always 'unverified'. |

## id_history

Ids that were in a published release and are no longer active: withdrawn (the record left the release) or merged into another id. Ids are never reused.

Primary key: `id`.

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes | The retired id. |
| `table` | string | yes | Which table it belonged to. |
| `status` | string | yes | withdrawn or merged. Values: `withdrawn`, `merged`. |
| `replaced_by` | string |  | For merged ids, the id that replaces it. |
| `since` | string | yes | The first published release that carried it. |
| `until` | string |  | Release that retired it. |
