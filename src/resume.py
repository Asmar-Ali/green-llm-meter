"""Continue a run or a judging pass that stopped partway, for example at the plan limit."""

import csv
import json
from pathlib import Path

import meter

KEY = ("run_id", "variant", "question_id")


def key(row: dict) -> tuple:
    return tuple(row[name] for name in KEY)


def saved_records(path: Path) -> list[dict]:
    """The saved answers. A last line cut off mid-write is removed from the file."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").split("\n")
    tail = lines.pop()  # empty when the file ends with a complete line
    if tail:
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return [json.loads(line) for line in lines]


def saved_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def discard_unfinished(log: Path, finished: set[tuple]) -> int:
    """Move calls that never produced a result out of the log, so they are not counted twice.

    They are kept in a second file, <log>_discarded.csv. Returns how many were moved.
    """
    rows = saved_rows(log)
    orphans = [row for row in rows if key(row) not in finished]
    if not orphans:
        return 0
    for row in orphans:
        meter.append_row(log.with_name(f"{log.stem}_discarded.csv"), row)
    temporary = log.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    for row in rows:
        if key(row) in finished:
            meter.append_row(temporary, row)
    if temporary.exists():
        temporary.replace(log)
    else:
        log.unlink()
    return len(orphans)
