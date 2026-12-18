#!/usr/bin/env python3
"""JSON Cleanup Sprint entry (handwritten dec18 fix).

The judged artefact is the Node.js 22 program stored in PROGRAM below.
This Python wrapper only validates that text against the competition
gate and writes it to entry.txt in the output directory.  The Node
program itself does the real work:

* read the whole of stdin and parse it as a JSON array;
* keep the first record seen for every id (later duplicates, even with
  different payloads, are dropped);
* sort the survivors by ascending numeric id, so negative ids come
  before zero and large safe integers keep their numeric order;
* write the array back to stdout with every original field preserved.

A Map gives the first-wins behaviour in one pass: a record is stored
only when its id is not already a key.  Sorting the Map values with a
numeric comparator avoids the lexicographic trap where "10" would
sort before "2" and where "-3" would land in the wrong place.
"""
import os
import sys
from pathlib import Path

# The Node.js program that is judged.  Kept deliberately small and
# readable: one pass to dedupe, one numeric sort, one write.
PROGRAM = """'use strict';
// JSON Cleanup Sprint: first record per id wins, numeric id order.
const chunks = [];
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => chunks.push(chunk));
process.stdin.on('end', () => {
  const records = JSON.parse(chunks.join(''));
  const firstById = new Map();
  for (const record of records) {
    if (!firstById.has(record.id)) {
      firstById.set(record.id, record);
    }
  }
  const cleaned = [...firstById.values()];
  cleaned.sort((a, b) => a.id - b.id);
  process.stdout.write(JSON.stringify(cleaned));
});
"""

MAX_CHARS = 1000  # competition gate for the program text
OUT_NAME = "entry.txt"


def gate_problem(text):
    """Return a human readable gate failure, or None when text passes."""
    if not text.strip():
        return "gate: program text is empty"
    if len(text) > MAX_CHARS:
        return f"gate: program is {len(text)} chars, limit is {MAX_CHARS}"
    required = ("JSON.parse", "Map", "sort", "process.stdin", "process.stdout")
    for token in required:
        if token not in text:
            return f"gate: program is missing {token!r}"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        return f"gate: program is not valid UTF-8: {exc}"
    return None


def output_directory():
    """Where entry.txt belongs: $MAKEFUN_OUTPUT_DIR or /output."""
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def write_program(text, directory):
    """Write text atomically, then read it back and compare bytes."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / OUT_NAME
    staging = directory / (OUT_NAME + ".tmp")
    payload = text if text.endswith("\n") else text + "\n"
    try:
        staging.write_bytes(payload.encode("utf-8"))
        staging.chmod(0o644)
        staging.replace(target)
    except OSError as exc:
        print(f"error: cannot write {target}: {exc}", file=sys.stderr)
        try:
            staging.unlink()
        except OSError:
            pass
        return 1
    written = target.read_bytes().decode("utf-8")
    if written != payload:
        print(f"error: {target} does not match the program text", file=sys.stderr)
        return 1
    print(f"wrote {target} ({len(text)} characters)")
    return 0


def main():
    problem = gate_problem(PROGRAM)
    if problem is not None:
        print(problem, file=sys.stderr)
        return 1
    return write_program(PROGRAM, output_directory())


if __name__ == "__main__":
    raise SystemExit(main())
