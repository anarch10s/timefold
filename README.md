# timefold

Merge small CSV timelines after export. Timefold sorts by UTC without losing the timestamp recorded by each source. Each output row points back to the input filename and the first physical line of its CSV record.

```sh
python3 timefold.py sample.csv
```

The workstation event wins by one nanosecond, even though it appears second in the file:

```json
{"utc":"2026-11-02T07:13:04.125000000Z","original_timestamp":"2026-11-02T02:13:04.125-05:00","source":"lab-workstation","event":"desktop unlocked","file":"sample.csv","line":3}
```

Use one or more UTF-8 files with the exact header `timestamp,source,event`. Timestamps require seconds and either `Z` or a numeric UTC offset; up to nine fractional digits are preserved. Timefold does not guess a timezone for a local timestamp. Ties are ordered by input basename and line, so use distinct basenames. Invalid input exits 1 before writing JSONL. A header-only file is valid and contributes no events.

Python 3.9+; standard library only. All rows are kept in memory. This is a derived timeline, not an artifact parser or an acquisition tool. It does not correct clock skew or prove that an event took place. Keep the original exports. The sample uses invented records.

```sh
python3 -m unittest -v
```

[Plaso](https://github.com/log2timeline/plaso) is a useful reference for the broader timeline workflow; this tool only handles CSVs in its documented format.
