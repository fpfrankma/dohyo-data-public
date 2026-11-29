#!/usr/bin/env python3
"""Validate a Dohyo Data open-data release directory. Standalone: Python 3.8+ stdlib only, reads nothing but the release.

    python validate_release.py path/to/dohyo-open-data-<version>

Checks, and exits non-zero on any error:
  1. integrity  every file listed in SHA256SUMS has that hash; MANIFEST.json agrees
  2. schema     each CSV's header is its schema's field list; every cell parses as its type and meets its
                constraints (required, enum, pattern, minimum); primary keys are unique; foreign keys resolve
  3. formats    each JSON Lines file holds the same rows as its CSV; the SQLite file (if present) the same counts
  4. logic      winners are one of the two wrestlers; a decided bout has a winner; nobody wrestles himself;
                the count columns equal the counts in the tables; a tournament with withheld records is never
                'complete'; retired ids appear in no table
  5. release    no record from a withheld category (machine-extracted, private, youth divisions, restricted sources)
                and no contact details (emails, phone numbers) anywhere
"""
import collections
import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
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
URL_OK = re.compile(r"^https?://[^\s/$.?#][^\s]*$")
BAD_NAME = re.compile(r"[\d?@\[\]\u00b2\u00b3\u00b9\u2070-\u209f\u2150-\u218f]|\b(born|dob|do not publish|"
                      r"(?:fif|six|seven|eigh|nine|thir|four)teen|twelve|eleven)\b|\(\s*minor\b", re.I)   # 'Age' is a given name    # a nickname in parentheses is fine; digits are not    # an age shows as digits; 'Age' is a given name
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|[A-Za-z0-9._%+-]+\s*[\[(]\s*at\s*[\])]\s*[A-Za-z0-9.-]+"
                   r"(\s*[\[(]\s*dot\s*[\])]\s*[A-Za-z]{2,})+", re.I)
PHONE = re.compile(r"(?<![\w/=.-])(?:\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}|\+\d{1,3}[ .-]?\d{2,4}[ .-]\d{3,4}[ .-]\d{3,4})(?![\w/.-])")
INTERNAL_CELL = re.compile(r"data/raw|(?<![\w.])raw/|normalized/|scl-stats|\.jsonl\b|\.txt\b|event_levels\.json|"
                           r"initiative/|NOTES\.md|PENDING/|private/")
FREE_TEXT = {"name_1", "name_2", "event_name", "division", "name", "name_variant", "label", "location", "method", "round", "publisher", "governing_body",
             "completeness_basis", "source_labels", "identity_flags", "category"}


class Report:
    def __init__(self):
        self.errors, self.notes = [], []

    def err(self, msg):
        if len(self.errors) < 200:
            self.errors.append(msg)
        elif len(self.errors) == 200:
            self.errors.append("... more errors not shown")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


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
    with open(path, encoding="utf-8", newline="") as fh:
        raw = fh.read()
    if raw.startswith("﻿"):
        rep.err("%s: has a byte-order mark" % res["path"])
    rd = csv.reader(raw.splitlines())
    header = next(rd)
    if header != [f["name"] for f in fields]:
        rep.err("%s: header %s != schema %s" % (res["path"], header, [f["name"] for f in fields]))
        return []
    rows = []
    for n, line in enumerate(rd, 2):
        if len(line) != len(fields):
            rep.err("%s:%d: %d cells, expected %d" % (res["path"], n, len(line), len(fields)))
            continue
        rows.append({f["name"]: parse(v, f, rep, "%s:%d" % (res["path"], n)) for f, v in zip(fields, line)})
    return rows


def main(root):
    rep = Report()
    dp = json.load(open(os.path.join(root, "datapackage.json"), encoding="utf-8"))
    # 1. integrity
    sums = {}
    for line in open(os.path.join(root, "SHA256SUMS"), encoding="utf-8"):
        if line.strip():
            h, name = line.rstrip("\n").split("  ", 1)
            sums[name] = h
    for name, h in sums.items():
        p = os.path.join(root, name)
        if not os.path.exists(p):
            rep.err("SHA256SUMS lists a missing file: %s" % name)
        elif sha256(p) != h:
            rep.err("checksum mismatch: %s" % name)
    man = json.load(open(os.path.join(root, "MANIFEST.json"), encoding="utf-8"))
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
    # 2. schema
    tables = {}
    for res in dp["resources"]:
        tables[res["name"]] = load(root, res, rep)
    for res in dp["resources"]:
        rows, sch = tables[res["name"]], res["schema"]
        pk = sch["primaryKey"] if isinstance(sch["primaryKey"], list) else [sch["primaryKey"]]
        c = Counter(tuple(r[k] for k in pk) for r in rows)
        dup = [k for k, n in c.items() if n > 1]
        if dup:
            rep.err("%s: %d duplicate primary keys, e.g. %r" % (res["name"], len(dup), dup[0]))
        for fk in sch.get("foreignKeys", []):
            target = {r[fk["reference"]["fields"][0]] for r in tables.get(fk["reference"]["resource"], [])}
            col = fk["fields"][0]
            missing = [r[col] for r in rows if r[col] is not None and r[col] not in target]
            if missing:
                rep.err("%s.%s: %d values not in %s, e.g. %r" % (res["name"], col, len(missing),
                                                               fk["reference"]["resource"], missing[0]))
    # 3. formats
    for res in dp["resources"]:
        jp = os.path.join(root, res["path"].replace("csv/", "jsonl/").replace(".csv", ".jsonl"))
        if not os.path.exists(jp):
            rep.err("missing JSON Lines file for %s" % res["name"])
            continue
        js = [json.loads(l) for l in open(jp, encoding="utf-8") if l.strip()]
        if len(js) != len(tables[res["name"]]):
            rep.err("%s: %d JSON Lines rows v %d CSV rows" % (res["name"], len(js), len(tables[res["name"]])))
            continue
        for a, b in zip(js, tables[res["name"]]):
            norm = {k: (v if v not in ([],) else None) for k, v in a.items()}
            if norm != b:
                rep.err("%s: JSON Lines row differs from CSV: %r" % (res["name"], a))
                break
    sq = os.path.join(root, "dohyo.sqlite")
    if os.path.exists(sq):
        con = sqlite3.connect(sq)
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
        described = {res["name"] for res in dp["resources"]}
        if names != described:
            rep.err("dohyo.sqlite holds tables the package does not describe: %s" % sorted(names ^ described))
        for res in dp["resources"]:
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
        con.close()
    # 4. logic
    B, P, A, T, D, S = (tables.get(x, []) for x in ("bouts", "placings", "athletes", "tournaments", "divisions", "sources"))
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
    for h in tables.get("id_history", []):
        if h["id"] in active:
            rep.err("retired id %s is still in a table" % h["id"])
    # 5. release rules
    for r in B + P:
        if r["evidence_type"] in WITHHELD_EVIDENCE:
            rep.err("%s: withheld evidence type %s" % (r.get("bout_id") or r.get("placing_id"), r["evidence_type"]))
    for c in tables.get("commentary_bouts", []):
        for lab in (c["division"], c["event_name"]):
            if lab and YOUTH_STRICT.search(lab) and not NOT_YOUTH.search(lab):
                rep.err("commentary %s: reads as a youth event: %r" % (c["commentary_bout_id"], lab))
        for nm in (c["name_1"], c["name_2"]):
            if BAD_NAME.search(nm or ""):
                rep.err("commentary %s: name carries digits or marks: %r" % (c["commentary_bout_id"], nm))
        if not re.match(r"^https://www\.youtube\.com/watch\?v=[\w-]+(&t=\d+s)?$", c["video_url"] or ""):
            rep.err("commentary %s: video_url is not a YouTube watch link: %r" % (c["commentary_bout_id"], c["video_url"]))
        if c["verification_status"] != "unverified":
            rep.err("commentary %s: must be marked unverified" % c["commentary_bout_id"])
    for t in T:
        if YOUTH_STRICT.search(t["name"] or "") and not NOT_YOUTH.search(t["name"] or ""):
            rep.err("tournament %s: name reads as an age-group event: %r" % (t["tournament_id"], t["name"]))
    for a in A:
        if BAD_NAME.search(a["name"] or ""):
            rep.err("athlete %s: name carries digits, dates or marks: %r" % (a["athlete_id"], a["name"]))
    for n in tables.get("athlete_names", []):
        if BAD_NAME.search(n["name_variant"] or ""):
            rep.err("athlete_names %s: %r carries digits, dates or marks" % (n["athlete_id"], n["name_variant"]))
    cleared = dp.get("dohyo:cleared_hosts")
    cleared_paths = dp.get("dohyo:cleared_paths") or {}
    for s_ in S:
        for u in (s_["url"], s_["original_url"]):
            if not u:
                continue
            if not URL_OK.match(u):
                rep.err("source %s: not a URL: %r" % (s_["source_id"], u[:80]))
                continue
            # a Wayback capture is judged by the page it captured (RC3 review: wrapped hosts and paths passed)
            wb = re.match(r"https?://web\.archive\.org/web/[^/]+/(https?://.+)$", u)
            if wb:
                u = wb.group(1)
            h = re.sub(r"^www\.", "", re.match(r"https?://([^/:\s]+)", u).group(1).lower())
            if any(h == x or h.endswith("." + x) for x in RESTRICTED_HOSTS):
                rep.err("source %s: restricted host %s" % (s_["source_id"], h))
            if cleared is not None and h != "web.archive.org" and not any(h == c or h.endswith("." + c) for c in cleared):
                rep.err("source %s: host %s is not a cleared publisher" % (s_["source_id"], h))
            for c, paths in cleared_paths.items():
                path = re.sub(r"^https?://[^/]+", "", u) or "/"
                if (h == c or h.endswith("." + c)) and not any(path.startswith(x) for x in paths):
                    rep.err("source %s: %s is cleared only under %s" % (s_["source_id"], h, ", ".join(paths)))
        if not s_["url"]:
            rep.err("source %s: no public URL" % s_["source_id"])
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
    for d in D:
        for lab in [d["label"]] + (d["source_labels"] or []):
            if (YOUTH.search(lab or "") or YOUTH_STRICT.search(lab or "")) and \
                    not (NOT_YOUTH.search(lab) and not re.search(r"(?i)\b(kids?|junior|youth)\b", lab)):
                rep.err("division %s: label reads as a youth division: %r" % (d["division_id"], lab))
    for s in S:
        for u in (s["url"], s["original_url"]):
            if u and any(h in u for h in RESTRICTED_HOSTS):
                rep.err("source %s: restricted host %s" % (s["source_id"], u))
    for res in dp["resources"]:
        for r in tables[res["name"]]:
            for k, v in r.items():
                for x in (v if isinstance(v, list) else [v]):
                    if isinstance(x, str) and (EMAIL.search(x) or (k in FREE_TEXT and PHONE.search(x))):
                        rep.err("%s.%s: looks like contact details: %r" % (res["name"], k, x[:80]))
                    if isinstance(x, str) and k not in ("url", "original_url") and INTERNAL_CELL.search(x):
                        rep.err("%s.%s: mentions an internal path: %r" % (res["name"], k, x[:80]))
    # the documents ship publicly: no internal paths or private file names
    internal = re.compile(r"\binitiative/|NOTES\.md|PENDING/|(?<![\w.])raw/|(?<![\w.])private/|normalized/|\.claude|"
                          r"maint/state|C:\\\\Users|event_levels\.json|release_policy\.json")
    for name in sorted(os.listdir(root)):
        if name.endswith((".md", ".json", ".cff")) and name not in ("MANIFEST.json",):
            for n, line in enumerate(open(os.path.join(root, name), encoding="utf-8"), 1):
                if internal.search(line):
                    rep.err("%s:%d: mentions an internal path: %r" % (name, n, internal.search(line).group(0)))
                if EMAIL.search(line) or PHONE.search(line):
                    rep.err("%s:%d: contact details in a document" % (name, n))
    counts = {k: len(v) for k, v in tables.items()}
    print("checked %s: %s" % (dp.get("version"), ", ".join("%s %d" % kv for kv in counts.items())))
    if rep.errors:
        print("%d ERROR(S)" % len(rep.errors))
        for e in rep.errors:
            print("  - " + e)
        return 1
    print("OK: integrity, schema, formats, logic and release rules all pass")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
