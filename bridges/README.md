# Bridges

SNIFFTEST reads one kind of file: the CSV in [`docs/INPUT.md`](../docs/INPUT.md). An office's own export is turned into that CSV by a **bridge**: a program for one source format, kept outside the tool. These bridges call the study's per-source readers (`study/readers/*.py`) and write what the reader's table holds. They do not change a number.

## Run one

```text
python -I bridges/bridge.py <reader> <data root> [reader argument] --out=<file.csv or folder>
```

Writes `<name>.csv` (the table's own name) and prints polls, contests and rows. Example: `bridge.py ca_sk <data root> ca-sk-2024-10-28 --out=out/`.

## Run all

```text
nice -n 15 python -I bridges/run_all.py <data root> --tables=<folder of referendum .parquet tables> [--out=<folder>] [--capacity=2]
```

The same jobs as `study/portdump_all.py`. Output goes to `/Volumes/Lexar/snifftest-derived/bridged/` (one CSV per source, named `<reader>__<argument>.csv` because two sources can share a table name; `_logs/`, and `_summary.csv` with reader, argument, name, ok or failed, last error line, seconds, polls, rows). A job whose `.ok` marker exists is skipped, so stopping and starting again resumes.

## Check against the study's dump

`python -I bridges/verify_dump.py <csv folder> <folder of .port.json dumps>` compares each CSV with `study/portdump.py`'s dump of the same source: poll ids, contests, answers, every vote, type, area, ballot, registered, voters, district.

## The bytes (a JavaScript twin writes the same, and the two are diffed)

- Columns, in order, each only when present: `poll,type,area,district,ballot,registered,voters,contest,answer,votes,kind`. `poll,type,area,contest,answer,votes,kind` are always there. `district` needs 2 or more distinct values; `ballot` is the table's style, with 2 or more distinct values; `registered` and `voters` come from the table's turnout, `voters` also from a contest's own `cast` counts.
- Rows are poll by poll in the table's order. The first poll lists every contest and every answer, blank votes included, so contests and answers first appear in table order; every later poll lists only the cells that have a count.
- Numbers: empty for NaN or missing; a whole float as an integer (`12.0` is `12`); any other float as Python's `repr`.
- Cells the reader filled with 0 where no candidate stood (`not_on_ballot`) are blank.
- `kind`: the table's kind, with `mixed` written as `contests`.
- Comma separated, `\n` line ends, UTF-8, no byte-order mark. A cell is quoted only when it holds a comma, quotation mark, or line break; quotation marks inside are doubled.
- `area` is the reader's own name for the poll's area (the table's `muni`), written as is.
