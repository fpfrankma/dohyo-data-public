#!/usr/bin/env python3
"""Validate a Dohyo Data open-data release directory. Standalone: Python 3.8+ stdlib only, reads nothing but the release.

    python validate_release.py path/to/dohyo-open-data-<version> [--sums TRUSTED_SHA256SUMS] [--no-plausibility]

Checks, and exits non-zero on any error:
  0. package    the release's own files are there (datapackage.json, SHA256SUMS, MANIFEST.json, dohyo.sqlite); the
                datapackage describes every table of the release format, each with its pinned primary key, the
                fields the checks below rely on and its foreign keys (a release may add tables and fields, never
                drop one); it carries its list of cleared publishers (dohyo:cleared_hosts)
  1. integrity  every file listed in SHA256SUMS has that hash; MANIFEST.json agrees; nothing unlisted ships. This
                shows the folder is whole and unchanged against its own checksum list, not that the list is the
                published one: pass --sums with the SHA256SUMS from the GitHub release or the Zenodo deposit to
                check that too
  2. schema     each CSV's header is its schema's field list; every cell parses as its type and meets its
                constraints (required, enum, pattern, minimum); primary keys are unique; foreign keys resolve
  3. formats    each JSON Lines file holds the same rows as its CSV; the SQLite database holds exactly the tables
                the package describes, each with the same rows as its CSV, cell for cell
  4. logic      winners are one of the two wrestlers; a decided bout has a winner; nobody wrestles himself;
                the count columns equal the counts in the tables; a tournament with withheld records is never
                'complete'; retired ids appear in no table
  5. plausibility  records that contradict each other, their tournament or their source, one rule per kind of
                error the outside audit of 0.1.0 found (24 Dec 2026): a US-state location with a foreign country
                code; one source giving one wrestler two places in a division, or a tournament citing the dated
                documents of two events; a placed wrestler with no bout whose surname matches the wrestler holding the
                division's bouts; one wrestler in a men's and a women's division of one tournament; a wrestler in a
                class two steps lighter than one they placed in within a year; one podium published as two divisions;
                one source label split between a sex-unknown and a sex-known division; a label naming another
                championship; a champion with no bout while the leading bout winner has no place; a complete round
                robin whose places contradict its wins. Rows marked 'conflicting' are exempt from the place rules
                where two sources disagree. --no-plausibility skips this step (0.1.0 predates it and fails it).
  6. release    no record from a withheld category (machine-extracted, private, restricted or uncleared sources),
                no youth event or division, and no contact details (emails, phone numbers) anywhere

Youth events are found by their labels: tournament names, division labels and commentary event names are matched
against age-group terms in some twenty languages (junior, cadet, U18, ...). A label in a language not on the list,
or one that names no age, is not caught. The under-18 rule for individual wrestlers is applied when a release is
built, from ages and birth years the release does not ship, so it cannot be re-checked here.
"""
import collections
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import urllib.parse
from collections import Counter

YOUTH_STRICT = re.compile(r"(?i)\b(u ?-? ?1[0-8]|under ?-? ?1[0-8]|ages? ?1[0-7]|ages 13|kids?|kid's|children|child|youth|"
                          r"juniors?|jr\.?|cadets?|cadete|kadet\w*|juniorzy|junioren|juvenil|infantil|jeunes?|minime|"
                          r"ungdom|gutt(er)?|jenter?|boys?|girls?|teens?|school|1[0-7] ?år ?- ?1[0-7] ?år|"
                          r"юниор\w*|юнош\w*|кадет\w*|детск\w*|девушк\w*|"
                          r"junior\w*|ifj[uú]s[aá]gi|serd[uü]l[oő]\w*|sch[uü]ler\w*|jugend\w*|little ones?|pee[- ]?wees?|"
                          r"dzieci|m[lł]odzi\w*|kadeci|ni[nñ]os|ni[nñ]as|юніор\w*|кадети|діт\w*|少年\w*|少女\w*|小学\w*|"
                          r"中学\w*|高校\w*|mirim|sub ?-? ?(?:1[0-8]|[1-9])|u ?-? ?[1-9]|under ?-? ?[1-9]|alev[ií]n\w*|"
                          r"ż[a]cy|zak\w*|gyermek\w*|di[aá]k\w*|kinder\w*|jeugd|pupillen|juunior\w*|noored|lapsed|"
                          r"poisid|мальчик\w*|юнак\w*|подрост\w*|первенств\w*|деца|schoolboys?|schoolgirls?|youths|"
                          r"minimes?|poussins?|benjamins|esordienti|ragazzi|cade[tț]i|nuoret|pojkar|flickor|"
                          r"\d{1,2} ?(?:&|and) ?under|(?:\d{1,2}|six|seven|eight|nine|ten|eleven|twelve|thirteen)[- ]?years?[- ]?olds?|"
                          r"little \w+|cubs|tots|baby\w*)(?!\w)")
YOUTH = re.compile(r"(?i)\b(u ?1[0-8]|under ?1[0-8]|kids?|youth|junior|juniors|jr\.?|ungdom|gutt(er)?|jenter?|boys?|"
                   r"girls?|cadets?|children|child|teens?|1[0-7] ?år ?- ?1[0-7] ?år|ages? 1[0-7]|yonen)\b")
NOT_YOUTH = re.compile(r"(?i)old boys|old guys|really old")    # masters classes ("Old Boys (40+)")
WITHHELD_EVIDENCE = {"transcript_called", "transcript_inferred", "private", "athlete_confirmed", "video"}
RESTRICTED_HOSTS = ("facebook.com", "fb.com", "instagram.com", "worldelitesumo.com",
                    "thebigsumo.com", "internationalsumoleague.com", "trillertv.com", "tiktok.com", "x.com",
                    "twitter.com", "youtube.com", "youtu.be", "docs.google.com", "drive.google.com")
BAD_NAME = re.compile(r"[\d?@\[\]\u00b2\u00b3\u00b9\u2070-\u209f\u2150-\u218f]|\b(born|dob|do not publish|"
                      r"(?:fif|six|seven|eigh|nine|thir|four)teen|twelve|eleven)\b|\(\s*minor\b", re.I)
# a nickname in parentheses is fine; an age shows as digits; 'Age' is a given name
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|[A-Za-z0-9._%+-]+\s*[\[(]\s*at\s*[\])]\s*[A-Za-z0-9.-]+"
                   r"(\s*[\[(]\s*dot\s*[\])]\s*[A-Za-z]{2,})+", re.I)
PHONE = re.compile(r"(?<![\w/=.-])(?:\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}|\+\d{1,3}[ .-]?\d{2,4}[ .-]\d{3,4}[ .-]\d{3,4})(?![\w/.-])")
INTERNAL_CELL = re.compile(r"data/raw|(?<![\w.])raw/|normalized/|scl-stats|\.jsonl\b|\.txt\b|event_levels\.json|"
                           r"initiative/|NOTES\.md|PENDING/|private/")
INTERNAL_DOC = re.compile(r"\binitiative/|NOTES\.md|PENDING/|(?<![\w.])raw/|(?<![\w.])private/|normalized/|\.claude|"
                          r"maint/state|C:\\\\Users|event_levels\.json|release_policy\.json")
FREE_TEXT = {"name_1", "name_2", "event_name", "division", "name", "name_variant", "label", "location", "method", "round", "publisher", "governing_body",
             "completeness_basis", "source_labels", "identity_flags", "category"}
WAYBACK = re.compile(r"^https?://web\.archive\.org/web/[^/]+/(.+)$")
YOUTUBE_WATCH = re.compile(r"^https://www\.youtube\.com/watch\?v=[\w-]+(&t=\d+s)?$")
REQUIRED_FILES = ("datapackage.json", "SHA256SUMS", "MANIFEST.json", "dohyo.sqlite")

# The release format, pinned so a package cannot pass by describing less of itself (review of 0.1.0, 29 Nov 2026):
# table -> (primary key, the fields the checks read, foreign keys as (field, table, field)). A release may add tables
# and fields (a MINOR version); dropping or re-keying one is a MAJOR change and needs this validator updated with it.
FORMAT = {
    "athletes": ("athlete_id", {"athlete_id", "name", "bout_count", "placing_count"}, []),
    "athlete_names": (["athlete_id", "name_variant"], {"athlete_id", "name_variant"},
                      [("athlete_id", "athletes", "athlete_id")]),
    "organizations": ("organization_id", {"organization_id"}, []),
    "tournaments": ("tournament_id", {"tournament_id", "name", "completeness", "bout_count", "placing_count",
                                      "division_count", "records_withheld", "organization_id"},
                    [("organization_id", "organizations", "organization_id")]),
    "divisions": ("division_id", {"division_id", "tournament_id", "label", "source_labels", "completeness",
                                  "bout_count", "placing_count"}, [("tournament_id", "tournaments", "tournament_id")]),
    "sources": ("source_id", {"source_id", "url", "original_url", "archived_copy", "record_count"}, []),
    "bouts": ("bout_id", {"bout_id", "tournament_id", "division_id", "athlete_1_id", "athlete_2_id", "winner_id",
                          "result", "evidence_type", "source_id", "corroborating_source_ids"},
              [("tournament_id", "tournaments", "tournament_id"), ("division_id", "divisions", "division_id"),
               ("athlete_1_id", "athletes", "athlete_id"), ("athlete_2_id", "athletes", "athlete_id"),
               ("winner_id", "athletes", "athlete_id"), ("source_id", "sources", "source_id")]),
    "placings": ("placing_id", {"placing_id", "tournament_id", "division_id", "athlete_id", "evidence_type",
                                "source_id", "corroborating_source_ids"},
                 [("tournament_id", "tournaments", "tournament_id"), ("division_id", "divisions", "division_id"),
                  ("athlete_id", "athletes", "athlete_id"), ("source_id", "sources", "source_id")]),
    "commentary_bouts": ("commentary_bout_id", {"commentary_bout_id", "tournament_id", "event_name", "division",
                                                "name_1", "name_2", "video_url", "verification_status"},
                         [("tournament_id", "tournaments", "tournament_id")]),
    "id_history": ("id", {"id"}, []),
}


class Report:
    def __init__(self):
        self.errors, self.notes = [], []

    def err(self, msg):
        if len(self.errors) < 400:
            self.errors.append(msg)
        elif len(self.errors) == 400:
            self.errors.append("... more errors not shown")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_sums(path, rep, label):
    """A SHA256SUMS file as {name: hash}; a malformed line is an error, not a crash."""
    sums = {}
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            m = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", line.rstrip("\r\n"))
            if not m:
                rep.err("%s:%d: not '<sha256>  <file>'" % (label, n))
                continue
            sums[m.group(2)] = m.group(1)
    return sums


def url_parts(u):
    """(host, path) of an http(s) URL, or None when it is not one: no scheme or host, credentials in it, a bad
    port, whitespace. The host is lower case, without port or user, and without a leading 'www.'."""
    if not isinstance(u, str) or re.search(r"\s", u):
        return None
    try:
        p = urllib.parse.urlsplit(u)
        p.port                                      # raises ValueError on a malformed port
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.hostname or "." not in p.hostname.strip("."):
        return None
    if p.username is not None or p.password is not None:
        return None
    return re.sub(r"^www\.", "", p.hostname), p.path or "/"


def parse(v, f, rep, where):
    typ, con = f["type"], f.get("constraints", {})
    if v == "":
        if con.get("required"):
            rep.err("%s: %s is required" % (where, f["name"]))
        return None
    if typ == "integer":
        if not re.fullmatch(r"-?\d+", v):
            rep.err("%s: %s=%r is not an integer" % (where, f["name"], v))
            return None
        x = int(v)
        if "minimum" in con and x < con["minimum"]:
            rep.err("%s: %s=%d below minimum %d" % (where, f["name"], x, con["minimum"]))
        return x
    if typ == "boolean":
        if v not in ("true", "false"):
            rep.err("%s: %s=%r is not true/false" % (where, f["name"], v))
        return v == "true"
    vals = v.split("|") if f.get("dohyo:list") else [v]
    for x in vals:
        if "enum" in con and x not in con["enum"]:
            rep.err("%s: %s=%r not in %s" % (where, f["name"], x, con["enum"]))
        if "pattern" in con and not re.fullmatch(con["pattern"], x):
            rep.err("%s: %s=%r does not match %s" % (where, f["name"], x, con["pattern"]))
    return vals if f.get("dohyo:list") else v


def load(root, res, rep):
    path = os.path.join(root, res["path"])
    fields = res["schema"]["fields"]
    if not os.path.exists(path):
        rep.err("%s: missing" % res["path"])
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        raw = fh.read()
    if raw.startswith("\ufeff"):
        rep.err("%s: has a byte-order mark" % res["path"])
    # the csv module splits the records itself: a quoted cell may hold a line break, and str.splitlines() would
    # also break on characters csv.writer does not quote (\x0b, \x0c, \x85, U+2028, U+2029)
    rd = csv.reader(io.StringIO(raw))
    header = next(rd, None)
    if header != [f["name"] for f in fields]:
        rep.err("%s: header %s != schema %s" % (res["path"], header, [f["name"] for f in fields]))
        return []
    rows = []
    for line in rd:
        n = rd.line_num
        if len(line) != len(fields):
            rep.err("%s:%d: %d cells, expected %d" % (res["path"], n, len(line), len(fields)))
            continue
        rows.append({f["name"]: parse(v, f, rep, "%s:%d" % (res["path"], n)) for f, v in zip(fields, line)})
    return rows


def foreign_keys(res):
    """The package's declared foreign keys for a table, plus the pinned ones, as (field, table, field)."""
    fks = [(fk["fields"][0], fk["reference"]["resource"], fk["reference"]["fields"][0])
           for fk in res["schema"].get("foreignKeys", [])]
    return fks + [x for x in FORMAT.get(res["name"], (None, None, []))[2] if x not in fks]


def check_package(root, dp, rep):
    """0. The release's own files, and the datapackage against the pinned format. False when the rest cannot run."""
    by_name = {}
    for res in dp.get("resources", []):
        if res.get("name") in by_name:
            rep.err("datapackage.json describes %s twice" % res["name"])
        by_name[res.get("name")] = res
    for name, (pk, need, fks) in FORMAT.items():
        res = by_name.get(name)
        if not res:
            rep.err("datapackage.json does not describe the %s table" % name)
            continue
        sch = res.get("schema") or {}
        if res.get("path") != "csv/%s.csv" % name:
            rep.err("%s: path %r, expected csv/%s.csv" % (name, res.get("path"), name))
        if sch.get("primaryKey") != pk:
            rep.err("%s: primary key %r, expected %r" % (name, sch.get("primaryKey"), pk))
        missing = need - {f.get("name") for f in sch.get("fields", [])}
        if missing:
            rep.err("%s: schema lacks %s" % (name, ", ".join(sorted(missing))))
    for res in by_name.values():
        for _col, target, _ref in foreign_keys(res):
            if target not in by_name:
                rep.err("%s: foreign key to %s, which the package does not describe" % (res["name"], target))
    cleared = dp.get("dohyo:cleared_hosts")
    if not isinstance(cleared, list) or not cleared or not all(isinstance(c, str) and c for c in cleared):
        rep.err("datapackage.json: dohyo:cleared_hosts must list the cleared publishers")
    if not isinstance(dp.get("dohyo:cleared_paths", {}), dict):
        rep.err("datapackage.json: dohyo:cleared_paths must map a host to its cleared paths")
    return not rep.errors


def check_integrity(root, rep, trusted=None):
    """1. SHA256SUMS against the files, MANIFEST.json against SHA256SUMS, nothing unlisted; and, given a trusted copy
    of SHA256SUMS, the release's own list against it."""
    sums = read_sums(os.path.join(root, "SHA256SUMS"), rep, "SHA256SUMS")
    for name, h in sums.items():
        p = os.path.join(root, name)
        if not os.path.exists(p):
            rep.err("SHA256SUMS lists a missing file: %s" % name)
        elif sha256(p) != h:
            rep.err("checksum mismatch: %s" % name)
    man = read_json(os.path.join(root, "MANIFEST.json"))
    for f in man["files"]:
        if sums.get(f["path"]) != f["sha256"]:
            rep.err("MANIFEST and SHA256SUMS disagree on %s" % f["path"])
    listed = {f["path"] for f in man["files"]} | {"MANIFEST.json", "SHA256SUMS"}
    for dp_, _dirs, files in os.walk(root):
        for f in files:
            rel = os.path.relpath(os.path.join(dp_, f), root).replace(os.sep, "/")
            if rel not in listed:
                rep.err("file not listed in MANIFEST.json: %s" % rel)
    if set(sums) != {f["path"] for f in man["files"]}:
        rep.err("SHA256SUMS and MANIFEST.json list different files")
    if trusted:
        want = read_sums(trusted, rep, "trusted SHA256SUMS")
        if want != sums:
            diff = sorted(set(want) ^ set(sums)) or sorted(k for k in want if want[k] != sums.get(k))
            rep.err("SHA256SUMS differs from the trusted copy, e.g. %s" % diff[0])


def check_schema(root, dp, rep):
    """2. Every table loaded and typed; primary keys unique; foreign keys (declared and pinned) resolve."""
    tables = {res["name"]: load(root, res, rep) for res in dp["resources"]}
    for res in dp["resources"]:
        rows, sch = tables[res["name"]], res["schema"]
        pk = sch["primaryKey"] if isinstance(sch["primaryKey"], list) else [sch["primaryKey"]]
        c = Counter(tuple(r[k] for k in pk) for r in rows)
        dup = [k for k, n in c.items() if n > 1]
        if dup:
            rep.err("%s: %d duplicate primary keys, e.g. %r" % (res["name"], len(dup), dup[0]))
        for col, target_name, ref in foreign_keys(res):
            target = {r[ref] for r in tables[target_name]}
            missing = [r[col] for r in rows if r[col] is not None and r[col] not in target]
            if missing:
                rep.err("%s.%s: %d values not in %s, e.g. %r" % (res["name"], col, len(missing), target_name, missing[0]))
    # a list of ids the schema cannot declare as a foreign key: every one is a source
    sources = {s["source_id"] for s in tables["sources"]}
    for name in ("bouts", "placings"):
        for r in tables[name]:
            for s in r["corroborating_source_ids"] or []:
                if s not in sources:
                    rep.err("%s %s: corroborating source %s is not a source" % (name, r.get("bout_id") or r.get("placing_id"), s))
    return tables


def check_formats(root, dp, tables, rep):
    """3. JSON Lines and SQLite against the CSVs."""
    for res in dp["resources"]:
        jp = os.path.join(root, res["path"].replace("csv/", "jsonl/").replace(".csv", ".jsonl"))
        if not os.path.exists(jp):
            rep.err("missing JSON Lines file for %s" % res["name"])
            continue
        with open(jp, encoding="utf-8") as fh:
            js = [json.loads(l) for l in fh if l.strip()]
        if len(js) != len(tables[res["name"]]):
            rep.err("%s: %d JSON Lines rows v %d CSV rows" % (res["name"], len(js), len(tables[res["name"]])))
            continue
        for a, b in zip(js, tables[res["name"]]):
            norm = {k: (v if v not in ([],) else None) for k, v in a.items()}
            if norm != b:
                rep.err("%s: JSON Lines row differs from CSV: %r" % (res["name"], a))
                break
    con = sqlite3.connect(os.path.join(root, "dohyo.sqlite"))
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
        described = {res["name"] for res in dp["resources"]}
        if names != described:
            rep.err("dohyo.sqlite and the package describe different tables: %s" % sorted(names ^ described))
        for res in dp["resources"]:
            if res["name"] not in names:
                continue
            fields = res["schema"]["fields"]
            got = [tuple(g) for g in con.execute('SELECT * FROM "%s"' % res["name"]).fetchall()]
            want = []
            for r in tables[res["name"]]:
                row = []
                for f in fields:
                    v = r[f["name"]]
                    if f.get("dohyo:list"):
                        v = json.dumps(v, ensure_ascii=False) if v else None
                    elif f["type"] == "boolean" and v is not None:
                        v = 1 if v else 0
                    row.append(v)
                want.append(tuple(row))
            got = [tuple(None if (f.get("dohyo:list") and x == "[]") else x for f, x in zip(fields, g)) for g in got]
            if sorted(map(repr, got)) != sorted(map(repr, want)):
                rep.err("dohyo.sqlite %s: contents differ from the CSV" % res["name"])
        if con.execute("PRAGMA foreign_key_check").fetchall():
            rep.err("dohyo.sqlite: foreign key check fails")
    except sqlite3.DatabaseError as e:
        rep.err("dohyo.sqlite: not a readable database (%s)" % e)
    finally:
        con.close()


def check_logic(dp, tables, rep):
    """4. Results that cannot be, and counts that do not add up."""
    B, P, A, T, D, S = (tables[x] for x in ("bouts", "placings", "athletes", "tournaments", "divisions", "sources"))
    for b in B:
        if b["athlete_1_id"] == b["athlete_2_id"]:
            rep.err("bout %s: a wrestler against himself" % b["bout_id"])
        if b["winner_id"] and b["winner_id"] not in (b["athlete_1_id"], b["athlete_2_id"]):
            rep.err("bout %s: winner is neither wrestler" % b["bout_id"])
        if b["result"] == "decided" and not b["winner_id"]:
            rep.err("bout %s: decided without a winner" % b["bout_id"])
        if b["result"] in ("draw", "no_result") and b["winner_id"]:
            rep.err("bout %s: %s with a winner" % (b["bout_id"], b["result"]))
    divt = {d["division_id"]: d["tournament_id"] for d in D}
    for r in B + P:
        if divt.get(r["division_id"]) != r["tournament_id"]:
            rep.err("%s: division belongs to another tournament" % (r.get("bout_id") or r.get("placing_id")))
    ab, ap = Counter(), Counter()
    for b in B:
        ab[b["athlete_1_id"]] += 1
        ab[b["athlete_2_id"]] += 1
    for p in P:
        ap[p["athlete_id"]] += 1
    for a in A:
        if a["bout_count"] != ab[a["athlete_id"]] or a["placing_count"] != ap[a["athlete_id"]]:
            rep.err("athlete %s: counts %d/%d, tables say %d/%d" % (a["athlete_id"], a["bout_count"], a["placing_count"],
                                                                   ab[a["athlete_id"]], ap[a["athlete_id"]]))
        if not ab[a["athlete_id"]] and not ap[a["athlete_id"]]:
            rep.err("athlete %s has no released result" % a["athlete_id"])
    tb, tp, td = Counter(b["tournament_id"] for b in B), Counter(p["tournament_id"] for p in P), Counter(d["tournament_id"] for d in D)
    for t in T:
        k = t["tournament_id"]
        if (t["bout_count"], t["placing_count"], t["division_count"]) != (tb[k], tp[k], td[k]):
            rep.err("tournament %s: counts do not match the tables" % k)
        if t["completeness"] == "complete" and t["records_withheld"]:
            rep.err("tournament %s: 'complete' with withheld records" % k)
    db, dpl = Counter(b["division_id"] for b in B), Counter(p["division_id"] for p in P)
    for d in D:
        if (d["bout_count"], d["placing_count"]) != (db[d["division_id"]], dpl[d["division_id"]]):
            rep.err("division %s: counts do not match the tables" % d["division_id"])
    sc = Counter()
    for r in B + P:
        sc[r["source_id"]] += 1
        for c in r["corroborating_source_ids"] or []:
            sc[c] += 1
    for s in S:
        if s["record_count"] != sc[s["source_id"]]:
            rep.err("source %s: record_count %d, tables say %d" % (s["source_id"], s["record_count"], sc[s["source_id"]]))
        if not s["url"] and not s["archived_copy"]:
            rep.err("source %s: neither a URL nor an archived copy" % s["source_id"])
    active = {r[res["schema"]["primaryKey"]] for res in dp["resources"] if isinstance(res["schema"]["primaryKey"], str)
              for r in tables[res["name"]] if res["name"] != "id_history"}
    for h in tables["id_history"]:
        if h["id"] in active:
            rep.err("retired id %s is still in a table" % h["id"])
    placed, fought = collections.defaultdict(set), collections.defaultdict(set)
    for p in P:
        placed[p["division_id"]].add(p["athlete_id"])
    for b in B:
        fought[b["division_id"]] |= {b["athlete_1_id"], b["athlete_2_id"]}
    for d in D:
        if d["completeness"] == "complete" and not placed[d["division_id"]] <= fought[d["division_id"]]:
            rep.err("division %s: 'complete' but a placed wrestler has no bout" % d["division_id"])
    for t in T:
        if t["completeness"] == "complete" and any(d["completeness"] not in ("complete", "placings_only")
                                                   for d in D if d["tournament_id"] == t["tournament_id"]):
            rep.err("tournament %s: 'complete' with a division that is not" % t["tournament_id"])


US_STATE_CODES = set("""AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND
OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR GU AS VI MP""".split())
US_STATE_NAMES = {"alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware",
                  "florida", "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky",
                  "louisiana", "maine", "maryland", "massachusetts", "michigan", "minnesota", "mississippi", "missouri",
                  "montana", "nebraska", "nevada", "new hampshire", "new jersey", "new mexico", "new york",
                  "north carolina", "north dakota", "ohio", "oklahoma", "oregon", "pennsylvania", "rhode island",
                  "south carolina", "south dakota", "tennessee", "texas", "utah", "vermont", "virginia", "washington",
                  "west virginia", "wisconsin", "wyoming", "district of columbia", "puerto rico", "guam"}
# a division the release itself marks as carrying a source's class label it knows to be wrong (COVERAGE, Known issues)
DISCLOSED_CLASS = "class as the source labels it; contradicted by its entrants"
# championship titles a division's source label may carry; one its own tournament's name does not carry means the
# division holds another championship's bracket
# (a multi-sport games' name is not one: the World Combat Games trials were brackets of the 2023 North American
# Championships)
TITLES = re.compile(r"(?i)north american|pan[- ]american|european|asian|oceania")
# a label that is nothing but sex and class ('Men 85', 'Seniors Male 70', 'Women +95', 'Senior Menn -70 kg'): its
# bare figure is the class; any other figure in a label may be an age ('Masters, 40+')
CLASS_FIGURE = re.compile(r"(?i)^(?:seniors?\s+)?(?:men|women|male|female|menn|kvinner)\s*[^\w+-]?\s*([+-]?)(\d{2,3})"
                          r"\s*(?:kg)?(?:\s*\(day \d\))?$")


def _surname(name):
    parts = re.sub(r"[^\w\s'-]", " ", (name or "").casefold()).split()
    return parts[-1] if parts else ""


def _figure(d):
    """(kind, kg) of a weight class as written: the release's weight limit, else a bare figure in the label ('Men 85',
    '+115'); None for open, unknown-without-figure and disclosed labels."""
    if DISCLOSED_CLASS in (d["label"] or "") or d["weight_class"] == "openweight":
        return None
    if d["weight_limit_kg"]:
        return d["weight_limit_kind"] or "under", d["weight_limit_kg"]
    m = CLASS_FIGURE.match((d["label"] or "").strip())
    if m and 40 <= int(m.group(2)) <= 160:
        return ("over" if m.group(1) == "+" else "under"), int(m.group(2))
    return None


def check_plausibility(dp, tables, rep):
    """5. Records that contradict each other, their own tournament or their own source. Each rule here is one kind of
    error the outside audit of 0.1.0 found (24 Dec 2026; finding numbers in brackets). A row the release marks
    `conflicting` is exempt where the rule is about places: the release has already said the sources disagree."""
    B, P, A, T, D = (tables[x] for x in ("bouts", "placings", "athletes", "tournaments", "divisions"))
    tour = {t["tournament_id"]: t for t in T}
    div = {d["division_id"]: d for d in D}
    name = {a["athlete_id"]: a["name"] for a in A}
    conflicting = lambda r: r["verification_status"] == "conflicting"

    # [02] a US-circuit tournament placed in a US state is in the United States
    for t in T:
        tail = (t["location"] or "").split(",")[-1].strip()
        if t["circuit"] == "us" and (tail.upper() in US_STATE_CODES or tail.lower() in US_STATE_NAMES) \
                and t["country_code"] != "US":
            rep.err("tournament %s: located in the US state %r but country_code is %r"
                    % (t["tournament_id"], tail, t["country_code"]))

    places = collections.defaultdict(list)           # division -> [(athlete, place, row)]
    for p in P:
        places[p["division_id"]].append(p)
    dbouts = collections.defaultdict(list)
    for b in B:
        dbouts[b["division_id"]].append(b)

    # [01] one athlete, one place per division (several places = rows of several events or a copy filed twice)
    for k, ps in places.items():
        got = collections.defaultdict(set)
        for p in ps:
            if not conflicting(p):
                got[p["athlete_id"]].add(p["place"])
        for a, pl in got.items():
            if len(pl) > 1:
                rep.err("division %s: %s holds places %s" % (k, a, ", ".join(str(x) for x in sorted(pl))))

    # [101] a tournament's records come from one dated event: a source cited only by day-dated tournaments of one
    # date is that date's; one tournament citing sources of two such dates mixes two events
    S = {s["source_id"]: s for s in tables["sources"]}
    doc_of = lambda sid: (S[sid]["archived_sha256"] or S[sid]["url"] or sid) if sid in S else sid
    doc_dates = collections.defaultdict(set)
    t_docs = collections.defaultdict(set)
    for r in B + P:
        t = tour.get(r["tournament_id"])
        doc = doc_of(r["source_id"])
        t_docs[r["tournament_id"]].add(doc)
        if t and t["date_precision"] == "day" and t["start_date"]:
            doc_dates[doc].add(t["start_date"][:10])     # an undated tournament neither dates a source nor undates it
    dated = {doc: next(iter(ds)) for doc, ds in doc_dates.items() if len(ds) == 1}
    width = {"day": 10, "month": 7, "year": 4}
    for k, docs in t_docs.items():
        t = tour.get(k) or {}
        own = (t.get("start_date") or "")[:width.get(t.get("date_precision"), 0)]
        # only dates the tournament's own date allows (a newsletter years later reporting it is not another event)
        ds = {dated[d] for d in docs if d in dated and own and dated[d].startswith(own)}
        if len(ds) > 1:
            rep.err("tournament %s: its sources belong to events of %s" % (k, " and ".join(sorted(ds))))

    # [01] one source cannot give one athlete two places in one division: such rows are several events' results
    # filed as one (conflicting or not: a conflict is two sources disagreeing)
    for k, ps in places.items():
        by = collections.defaultdict(set)
        for p in ps:
            by[(p["athlete_id"], p["source_id"])].add(p["place"])
        for (a, sid), pl in sorted(by.items()):
            if len(pl) > 1:
                rep.err("division %s: source %s gives %s places %s" % (k, sid, a, ", ".join(str(x) for x in sorted(pl))))

    # [100] in a division whose bouts include every other placed wrestler, the one placed wrestler with no bout
    # shares a surname with an unplaced wrestler holding bouts there: two relatives' records filed under one id (or one
    # person under two spellings). A division missing several placed wrestlers' bouts is a partial record, not this
    for k, ps in places.items():
        fought = {x for b in dbouts[k] for x in (b["athlete_1_id"], b["athlete_2_id"])}
        placed_ = {p["athlete_id"] for p in ps}
        boutless = placed_ - fought
        if not fought or len(boutless) != 1:
            continue
        lone = next(iter(boutless))
        sn = _surname(name.get(lone))
        kin = sorted(x for x in fought - placed_ if sn and _surname(name.get(x)) == sn)
        if kin:
            rep.err("division %s: %s is placed without a bout, and %s of the same surname holds its bouts"
                    % (k, lone, ", ".join(kin)))

    # [221] one person does not wrestle in a men's and a women's division of one tournament
    sexes = collections.defaultdict(set)
    for r in B + P:
        sx = (div.get(r["division_id"]) or {}).get("sex")
        if sx in ("men", "women"):
            for x in ((r["athlete_1_id"], r["athlete_2_id"]) if "bout_id" in r else (r["athlete_id"],)):
                sexes[(r["tournament_id"], x)].add(sx)
    for (t, x), sx in sorted(sexes.items()):
        if len(sx) > 1:
            rep.err("tournament %s: %s has results in both a men's and a women's division" % (t, x))

    # [220] a wrestler who places in a class two steps heavier within a year cannot also make a light class. Only an
    # international class is a floor: US opens let a light wrestler enter up (one lightweight took five golds at one)
    dated_places = collections.defaultdict(list)     # athlete -> [(date, kind, kg, division)]
    for p in P:
        d, t = div.get(p["division_id"]), tour.get(p["tournament_id"])
        f = _figure(d) if d else None
        if f and f[0] == "over" and t and t["circuit"] == "us":
            continue
        if f and t and t["start_date"] and d["sex"] in ("men", "women"):
            dated_places[p["athlete_id"]].append((t["start_date"][:10], f[0], f[1], p["division_id"], d["sex"]))
    for a, xs in dated_places.items():
        for (d1, k1, kg1, dv1, s1) in xs:
            if k1 != "under":
                continue
            for (d2, k2, kg2, dv2, s2) in xs:
                floor = kg2 if k2 == "over" else None
                if floor and s1 == s2 and floor - kg1 >= 30 and abs(int(d1[:4]) - int(d2[:4])) <= 1 \
                        and abs((int(d1[:4]) * 12 + int(d1[5:7] or 1)) - (int(d2[:4]) * 12 + int(d2[5:7] or 1))) <= 12:
                    rep.err("division %s: %s places in an under-%d kg class within a year of placing over %d kg (%s)"
                            % (dv1, a, kg1, floor, dv2))
                    break

    # [95, 158] one podium published twice in one tournament: two divisions of one age group and sex (or one of
    # them unknown), with no source in common, that share two or more (athlete, place) rows; an open class beside a
    # weight class is exempt (one wrestler may win both)
    dsrc = collections.defaultdict(set)
    for r in B + P:
        dsrc[r["division_id"]].add(r["source_id"])
    pod = {k: {(p["athlete_id"], p["place"]) for p in ps} for k, ps in places.items()}
    by_t = collections.defaultdict(list)
    for d in D:
        if pod.get(d["division_id"]):
            by_t[d["tournament_id"]].append(d)
    for t, ds in by_t.items():
        for i, x in enumerate(ds):
            for y in ds[i + 1:]:
                if x["age_group"] != y["age_group"] or "unknown" not in (x["sex"], y["sex"]) and x["sex"] != y["sex"]:
                    continue
                if (x["weight_class"] == "openweight") != (y["weight_class"] == "openweight"):
                    continue
                if dsrc[x["division_id"]] & dsrc[y["division_id"]]:
                    continue
                shared = pod[x["division_id"]] & pod[y["division_id"]]
                # a two-wrestler field may win two classes (one enters up), so two shared places count only when
                # both podiums are larger
                if len(shared) >= 3 or len(shared) == 2 and min(len(pod[x["division_id"]]),
                                                                  len(pod[y["division_id"]])) >= 3:
                    rep.err("tournament %s: divisions %s and %s publish the same podium (%d places)"
                            % (t, x["division_id"], y["division_id"], len(shared)))

    # [61] one source label, one division: a label filed under a sex-unknown division and a sex-known one of the same
    # tournament is one division split record by record
    labels = collections.defaultdict(lambda: collections.defaultdict(set))
    for d in D:
        for lab in d["source_labels"] or []:
            labels[d["tournament_id"]][lab].add(d["sex"])
    for t, labs in labels.items():
        for lab, sx in labs.items():
            # a label used for both sexes ('middleweight') leaves an unknown-sex record honestly unknown; a label that
            # names no division at all ('not stated') joins nothing
            if "unknown" in sx and len(sx - {"unknown", "mixed"}) == 1 and \
                    not re.fullmatch(r"(?i)\s*(not stated|unknown|unnamed( division)?|n/?a)?\s*", lab):
                rep.err("tournament %s: the label %r is split between a sex-unknown and a sex-known division" % (t, lab))

    # [60] a division whose source label names another championship holds that championship's bracket
    for d in D:
        tname = (tour.get(d["tournament_id"]) or {}).get("name") or ""
        for lab in d["source_labels"] or []:
            for m in TITLES.finditer(lab):
                if m.group(0).lower() not in tname.lower():
                    rep.err("division %s: its label %r names a championship (%s) its tournament %s does not"
                            % (d["division_id"], lab, m.group(0), d["tournament_id"]))
                    break

    # [96, 130] places that contradict the division's own bouts
    for d in D:
        k = d["division_id"]
        bs = [b for b in dbouts[k] if b["result"] == "decided" and b["winner_id"]]
        ps = [p for p in places[k] if not conflicting(p)]
        if len(bs) < 2 or not ps:
            continue
        wins = collections.Counter(b["winner_id"] for b in bs)
        fought = {x for b in bs for x in (b["athlete_1_id"], b["athlete_2_id"])}
        placed = {p["athlete_id"]: p["place"] for p in ps}
        # [96] the gold has no bout here while the wrestler who won the most bouts here has no place: another class's
        # podium joined onto these bouts
        gold = [a for a, pl in placed.items() if pl == 1]
        top = max(wins.values())
        leaders = [a for a, w in wins.items() if w == top]
        if gold and all(g not in fought for g in gold) and all(x not in placed for x in leaders) \
                and len(placed.keys() & fought) < len(placed):
            rep.err("division %s: its champion has no bout in it, and its leading bout winner (%s) has no place"
                    % (k, ", ".join(sorted(leaders))))
        # [130] a complete round robin over exactly the placed wrestlers: a better place never goes to fewer wins
        pairs = collections.Counter(frozenset((b["athlete_1_id"], b["athlete_2_id"])) for b in bs)
        n = len(fought)
        if n >= 3 and set(placed) == fought and len(pairs) == n * (n - 1) // 2 and all(v == 1 for v in pairs.values()):
            for a, pa in placed.items():
                for c, pc in placed.items():
                    if pa < pc and wins[a] < wins[c]:
                        rep.err("division %s: a complete round robin places %s (%d wins) above %s (%d wins)"
                                % (k, a, wins[a], c, wins[c]))


def check_source_urls(dp, S, rep):
    """A source's URLs: real http(s) URLs; a Wayback capture judged by the page it captured; no restricted host;
    every host a cleared publisher, under its cleared paths where it has them."""
    cleared = dp["dohyo:cleared_hosts"]
    cleared_paths = dp.get("dohyo:cleared_paths") or {}
    under = lambda h, c: h == c or h.endswith("." + c)
    for s_ in S:
        for u in (s_["url"], s_["original_url"]):
            if not u:
                continue
            parts = url_parts(u)
            if not parts:
                rep.err("source %s: not a URL: %r" % (s_["source_id"], u[:80]))
                continue
            # a Wayback capture is judged by the page it captured (RC3 review: wrapped hosts and paths passed), and
            # that page must itself be a URL; a web.archive.org address that wraps nothing is not a source
            if parts[0] == "web.archive.org":
                wb = WAYBACK.match(u)
                parts = url_parts(wb.group(1)) if wb else None
                if not parts:
                    rep.err("source %s: a Wayback address that captures no URL: %r" % (s_["source_id"], u[:80]))
                    continue
            h, path = parts
            if any(under(h, x) for x in RESTRICTED_HOSTS):
                rep.err("source %s: restricted host %s" % (s_["source_id"], h))
            if not any(under(h, c) for c in cleared):
                rep.err("source %s: host %s is not a cleared publisher" % (s_["source_id"], h))
            for c, paths in cleared_paths.items():
                if under(h, c) and not any(path.startswith(x) for x in paths):
                    rep.err("source %s: %s is cleared only under %s" % (s_["source_id"], h, ", ".join(paths)))
            # belt and braces: a restricted host anywhere in the address (a redirect parameter, a wrapped link)
            if any(x in u for x in RESTRICTED_HOSTS):
                rep.err("source %s: restricted host in %s" % (s_["source_id"], u))
        if not s_["url"]:
            rep.err("source %s: no public URL" % s_["source_id"])


def check_release_rules(root, dp, tables, rep):
    """5. Nothing withheld, nothing youth, nothing private, in the tables or the documents."""
    B, P, A, T, D, S = (tables[x] for x in ("bouts", "placings", "athletes", "tournaments", "divisions", "sources"))
    for r in B + P:
        if r["evidence_type"] in WITHHELD_EVIDENCE:
            rep.err("%s: withheld evidence type %s" % (r.get("bout_id") or r.get("placing_id"), r["evidence_type"]))
    for c in tables["commentary_bouts"]:
        for lab in (c["division"], c["event_name"]):
            if lab and YOUTH_STRICT.search(lab) and not NOT_YOUTH.search(lab):
                rep.err("commentary %s: reads as a youth event: %r" % (c["commentary_bout_id"], lab))
        for nm in (c["name_1"], c["name_2"]):
            if BAD_NAME.search(nm or ""):
                rep.err("commentary %s: name carries digits or marks: %r" % (c["commentary_bout_id"], nm))
        if not YOUTUBE_WATCH.match(c["video_url"] or ""):
            rep.err("commentary %s: video_url is not a YouTube watch link: %r" % (c["commentary_bout_id"], c["video_url"]))
        if c["verification_status"] != "unverified":
            rep.err("commentary %s: must be marked unverified" % c["commentary_bout_id"])
    for t in T:
        if YOUTH_STRICT.search(t["name"] or "") and not NOT_YOUTH.search(t["name"] or ""):
            rep.err("tournament %s: name reads as an age-group event: %r" % (t["tournament_id"], t["name"]))
    for a in A:
        if BAD_NAME.search(a["name"] or ""):
            rep.err("athlete %s: name carries digits, dates or marks: %r" % (a["athlete_id"], a["name"]))
    for n in tables["athlete_names"]:
        if BAD_NAME.search(n["name_variant"] or ""):
            rep.err("athlete_names %s: %r carries digits, dates or marks" % (n["athlete_id"], n["name_variant"]))
    check_source_urls(dp, S, rep)
    for d in D:
        for lab in [d["label"]] + (d["source_labels"] or []):
            if (YOUTH.search(lab or "") or YOUTH_STRICT.search(lab or "")) and \
                    not (NOT_YOUTH.search(lab) and not re.search(r"(?i)\b(kids?|junior|youth)\b", lab)):
                rep.err("division %s: label reads as a youth division: %r" % (d["division_id"], lab))
    for res in dp["resources"]:
        for r in tables[res["name"]]:
            for k, v in r.items():
                for x in (v if isinstance(v, list) else [v]):
                    if isinstance(x, str) and (EMAIL.search(x) or (k in FREE_TEXT and PHONE.search(x))):
                        rep.err("%s.%s: looks like contact details: %r" % (res["name"], k, x[:80]))
                    if isinstance(x, str) and k not in ("url", "original_url") and INTERNAL_CELL.search(x):
                        rep.err("%s.%s: mentions an internal path: %r" % (res["name"], k, x[:80]))
    # the documents ship publicly: no internal paths or private file names
    for name in sorted(os.listdir(root)):
        if name.endswith((".md", ".json", ".cff")) and name not in ("MANIFEST.json",):
            with open(os.path.join(root, name), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            for n, line in enumerate(lines, 1):
                if INTERNAL_DOC.search(line):
                    rep.err("%s:%d: mentions an internal path: %r" % (name, n, INTERNAL_DOC.search(line).group(0)))
                if EMAIL.search(line) or PHONE.search(line):
                    rep.err("%s:%d: contact details in a document" % (name, n))


def finish(rep, dp, tables):
    counts = {k: len(v) for k, v in tables.items()}
    print("checked %s: %s" % (dp.get("version"), ", ".join("%s %d" % kv for kv in counts.items())))
    if rep.errors:
        print("%d ERROR(S)" % len(rep.errors))
        for e in rep.errors:
            print("  - " + e)
        return 1
    print("OK: package, integrity, schema, formats, logic, plausibility and release rules all pass")
    return 0


def main(root, trusted=None, plausibility=True):
    rep = Report()
    missing = [f for f in REQUIRED_FILES if not os.path.exists(os.path.join(root, f))]
    if missing:
        rep.err("not a complete release: missing %s" % ", ".join(missing))
        return finish(rep, {}, {})
    dp = read_json(os.path.join(root, "datapackage.json"))
    if not check_package(root, dp, rep):
        return finish(rep, dp, {})              # the checks below read the pinned tables and fields
    check_integrity(root, rep, trusted)
    tables = check_schema(root, dp, rep)
    check_formats(root, dp, tables, rep)
    check_logic(dp, tables, rep)
    if plausibility:
        check_plausibility(dp, tables, rep)
    check_release_rules(root, dp, tables, rep)
    return finish(rep, dp, tables)


if __name__ == "__main__":
    args = sys.argv[1:]
    trusted = None
    plausibility = "--no-plausibility" not in args
    args = [a for a in args if a != "--no-plausibility"]
    if "--sums" in args:
        i = args.index("--sums")
        if i + 1 >= len(args):
            sys.exit(__doc__)
        trusted = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        sys.exit(__doc__)
    sys.exit(main(args[0], trusted, plausibility))
