#!/usr/bin/env python3
"""JSON Cleanup Sprint: One Program, Perfect Output - make.fun program/v1 entry.

Writes one text to /output/entry.txt (or $MAKEFUN_OUTPUT_DIR/entry.txt
for local checks). Runs on Python 3.13, standard library only; no network.
The text is validated against the competition gate BEFORE anything is
written: a missing/blank text or a text over the character limit fails
loudly (a clear message and a non-zero exit) instead of leaving a bad
file behind a success exit code.
"""
import os
import sys
from pathlib import Path

TEXT = '// Keep the first record per id, sort by numeric id, preserve all fields.\nlet input = "";\nprocess.stdin.setEncoding("utf8");\nprocess.stdin.on("data", (chunk) => { input += chunk; });\nprocess.stdin.on("end", () => {\n  const records = JSON.parse(input);\n  const firstById = new Map();\n  for (const record of records) {\n    if (!firstById.has(record.id)) firstById.set(record.id, record);\n  }\n  const cleaned = [...firstById.values()]\n    .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));\n  process.stdout.write(JSON.stringify(cleaned));\n});'
MAX_CHARS = 1000
MAX_WORDS = None
OUT_NAME = "entry.txt"
MARKERS = ()


def gate_error(text: str) -> str | None:
    """Return an error message if text fails the competition gate, else None."""
    if not text.strip():
        return "gate: text is empty or only whitespace"
    if len(text) > MAX_CHARS:
        return f"gate: text is {len(text)} characters, over the {MAX_CHARS} limit"
    if MAX_WORDS is not None and len(text.split()) > MAX_WORDS:
        return f"gate: text is {len(text.split())} words, over the {MAX_WORDS} limit"
    for marker in MARKERS:
        if marker not in text:
            return f"gate: text is missing required element {marker!r}"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        return f"gate: text is not valid UTF-8: {exc}"
    return None


def write_entry(text: str, out_dir: str) -> int:
    """Write text plus a trailing newline to out_dir/entry.txt, then verify it."""
    path = Path(out_dir) / OUT_NAME
    tmp_path = path.with_suffix(".txt.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_bytes((text + "\n").encode("utf-8"))
        tmp_path.chmod(0o644)
        tmp_path.replace(path)
    except OSError as exc:
        print(f"error: could not write {path}: {exc}", file=sys.stderr)
        try:
            tmp_path.unlink()
        except OSError:
            pass
        return 1
    with open(path, encoding="utf-8", newline="\n") as f:
        written = f.read()
    if written != text + "\n":
        print(f"error: wrote {path} but contents do not match", file=sys.stderr)
        return 1
    print(f"wrote {path} ({len(text)} characters)")
    return 0


def main() -> int:
    error = gate_error(TEXT)
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    return write_entry(TEXT, out_dir)


if __name__ == "__main__":
    raise SystemExit(main())
