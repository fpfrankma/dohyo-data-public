# Versions and identifiers

Releases are numbered `MAJOR.MINOR.PATCH`:

- **MAJOR**: a schema change that breaks existing readers (a removed or renamed field, a changed meaning).
- **MINOR**: new records, new sources, new fields.
- **PATCH**: corrections only.

Each release is immutable once published. Its `CHANGELOG.md` lists what changed, including ids retired or merged.

Ids (`A` athletes, `T` tournaments, `D` divisions, `B` bouts, `P` placings, `S` sources, `O` organizations) are
opaque and stable. An id never changes meaning and is never reused. When a record leaves the release its id is listed
in `id_history` as withdrawn; when two athletes turn out to be one person, one id is kept and the other is listed as
merged with `replaced_by`.

Release candidates (`-rcN`) may still change ids; ids are binding from the first release without a suffix.
