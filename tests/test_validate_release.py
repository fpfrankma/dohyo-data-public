"""tools/validate_release.py against the shipped 0.1.0 release and against copies broken one way each (the review of
29 Nov 2026). Each broken copy is resealed (SHA256SUMS and MANIFEST.json recomputed) so only the check under test
can fail.

    python -m unittest discover -s tests
"""
import csv
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RELEASE = os.path.join(REPO, "releases", "dohyo-open-data-0.1.0")
sys.path.insert(0, os.path.join(REPO, "tools"))
import validate_release as vr  # noqa: E402


def run(root, trusted=None):
    """(exit code, output) of the validator on root."""
    out, old = io.StringIO(), sys.stdout
    sys.stdout = out
    try:
        code = vr.main(root, trusted)
    finally:
        sys.stdout = old
    return code, out.getvalue()


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def reseal(root):
    """Recompute SHA256SUMS and MANIFEST.json for whatever files the copy now holds."""
    man = vr.read_json(os.path.join(root, "MANIFEST.json"))
    paths = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
            if rel not in ("MANIFEST.json", "SHA256SUMS"):
                paths.append(rel)
    paths.sort()
    old = {f["path"]: f for f in man["files"]}
    man["files"] = [dict(old.get(p, {"rows": None}), path=p, bytes=os.path.getsize(os.path.join(root, p)),
                         sha256=sha(os.path.join(root, p))) for p in paths]
    with open(os.path.join(root, "MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump(man, fh, indent=1)
    with open(os.path.join(root, "SHA256SUMS"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join("%s  %s\n" % (f["sha256"], f["path"]) for f in man["files"]))


class Copy:
    """A throwaway copy of the release to break."""

    def __enter__(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, "release")
        shutil.copytree(RELEASE, self.root)
        return self.root

    def __exit__(self, *a):
        shutil.rmtree(self.tmp, ignore_errors=True)


def edit_csv(root, table, fn):
    """Rewrite csv/<table>.csv after fn(rows) changes the list of dict rows (header kept)."""
    path = os.path.join(root, "csv", table + ".csv")
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
        fh.seek(0)
        header = next(csv.reader(fh))
    fn(rows)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)


def edit_dp(root, fn):
    path = os.path.join(root, "datapackage.json")
    dp = vr.read_json(path)
    fn(dp)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dp, fh, indent=1, ensure_ascii=False)


class TestShippedRelease(unittest.TestCase):
    def test_0_1_0_passes(self):
        code, out = run(RELEASE)
        self.assertEqual(code, 0, out)
        self.assertIn("all pass", out)

    def test_0_1_0_matches_a_trusted_copy_of_its_checksums_and_not_a_wrong_one(self):
        self.assertEqual(run(RELEASE, os.path.join(RELEASE, "SHA256SUMS"))[0], 0)
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "SHA256SUMS")
            with open(os.path.join(RELEASE, "SHA256SUMS"), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            lines[0] = "0" * 64 + lines[0][64:]
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            code, out = run(RELEASE, bad)
        self.assertEqual(code, 1)
        self.assertIn("differs from the trusted copy", out)


class TestCSV(unittest.TestCase):
    """Finding 1: the CSV is read by the csv module, not split on str.splitlines() first."""

    def test_a_quoted_line_break_and_splitlines_characters_survive(self):
        def odd(rows):
            rows[0]["name"] = "European Sumo\nFederation"
            rows[1]["name"] = rows[1]["name"] + "\x85 \x0b"
        with Copy() as root:
            edit_csv(root, "organizations", odd)
            # the JSON Lines and SQLite copies say the same, so only the CSV reading is under test
            jp = os.path.join(root, "jsonl", "organizations.jsonl")
            with open(jp, encoding="utf-8") as fh:
                js = [json.loads(l) for l in fh if l.strip()]
            js[0]["name"] = "European Sumo\nFederation"
            js[1]["name"] = js[1]["name"] + "\x85 \x0b"
            with open(jp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in js))
            con = sqlite3.connect(os.path.join(root, "dohyo.sqlite"))
            con.execute("UPDATE organizations SET name = ? WHERE organization_id = ?", (js[0]["name"], js[0]["organization_id"]))
            con.execute("UPDATE organizations SET name = ? WHERE organization_id = ?", (js[1]["name"], js[1]["organization_id"]))
            con.commit()
            con.close()
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 0, out)

    def test_a_short_row_is_reported_with_its_line(self):
        with Copy() as root:
            path = os.path.join(root, "csv", "organizations.csv")
            with open(path, "a", encoding="utf-8", newline="") as fh:
                fh.write("O999,Short\r\n")
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("csv/organizations.csv:", out)
        self.assertIn("2 cells, expected 4", out)


class TestRequiredParts(unittest.TestCase):
    """Findings 2 and 3: the database, every table of the format and the cleared-publisher list are required."""

    def test_the_database_is_required(self):
        with Copy() as root:
            os.remove(os.path.join(root, "dohyo.sqlite"))
            reseal(root)                             # even when the checksum list no longer mentions it
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("missing dohyo.sqlite", out)

    def test_a_dropped_table_fails_rather_than_reading_as_empty(self):
        with Copy() as root:
            edit_dp(root, lambda dp: dp.__setitem__("resources", [r for r in dp["resources"] if r["name"] != "sources"]))
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("does not describe the sources table", out)

    def test_a_dropped_foreign_key_is_still_enforced(self):
        def drop(dp):
            b = next(r for r in dp["resources"] if r["name"] == "bouts")
            b["schema"]["foreignKeys"] = [fk for fk in b["schema"]["foreignKeys"] if fk["fields"] != ["source_id"]]
        with Copy() as root:
            edit_dp(root, drop)
            edit_csv(root, "bouts", lambda rows: rows[0].__setitem__("source_id", "S99999"))
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("bouts.source_id: 1 values not in sources", out)

    def test_a_re_keyed_table_fails(self):
        def rekey(dp):
            next(r for r in dp["resources"] if r["name"] == "bouts")["schema"]["primaryKey"] = "tournament_id"
        with Copy() as root:
            edit_dp(root, rekey)
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("bouts: primary key", out)

    def test_the_cleared_publisher_list_is_required(self):
        with Copy() as root:
            edit_dp(root, lambda dp: dp.pop("dohyo:cleared_hosts"))
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("dohyo:cleared_hosts must list", out)

    def test_an_unknown_corroborating_source_fails(self):
        with Copy() as root:
            edit_csv(root, "bouts", lambda rows: rows[0].__setitem__("corroborating_source_ids", "S99999"))
            reseal(root)
            code, out = run(root)
        self.assertEqual(code, 1)
        self.assertIn("corroborating source S99999 is not a source", out)


class TestURLs(unittest.TestCase):
    """Finding 5: URLs are parsed by urllib.parse, not matched by regex."""

    def test_url_parts(self):
        self.assertEqual(vr.url_parts("https://www.usasumo.com/pdf/2002men.pdf"), ("usasumo.com", "/pdf/2002men.pdf"))
        self.assertEqual(vr.url_parts("https://Sumo.HU:8443"), ("sumo.hu", "/"))
        for bad in ("https://:x", "https://x@ussumo.org/", "https://user:pw@ussumo.org/", "ftp://ussumo.org/",
                    "https://ussumo.org:99999/", "https://ussumo", "https://ussumo.org/a b", "", None):
            self.assertIsNone(vr.url_parts(bad), bad)

    def check_url(self, url):
        with Copy() as root:
            edit_csv(root, "sources", lambda rows: rows[0].__setitem__("url", url))
            reseal(root)
            return run(root)

    def test_a_url_with_no_host_is_an_error_not_a_crash(self):
        code, out = self.check_url("https://:x")
        self.assertEqual(code, 1)
        self.assertIn("not a URL", out)

    def test_credentials_in_a_url_are_refused(self):
        code, out = self.check_url("https://x@ussumo.org/results")
        self.assertEqual(code, 1)
        self.assertIn("not a URL", out)

    def test_a_wayback_capture_is_judged_by_what_it_captured(self):
        code, out = self.check_url("https://web.archive.org/web/2020/https://www.facebook.com/somepage")
        self.assertEqual(code, 1)
        self.assertIn("restricted host facebook.com", out)
        code, out = self.check_url("https://web.archive.org/web/2020/https://:x")
        self.assertEqual(code, 1)
        self.assertIn("captures no URL", out)
        code, out = self.check_url("https://web.archive.org/web/2020/")
        self.assertEqual(code, 1)
        self.assertIn("captures no URL", out)

    def test_an_uncleared_publisher_fails(self):
        code, out = self.check_url("https://example.com/results.pdf")
        self.assertEqual(code, 1)
        self.assertIn("host example.com is not a cleared publisher", out)


if __name__ == "__main__":
    unittest.main()
