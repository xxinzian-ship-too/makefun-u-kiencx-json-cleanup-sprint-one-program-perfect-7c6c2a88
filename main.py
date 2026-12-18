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



# --- JSON cleanup helpers (handwritten dec18 retry) ------------------------
# Pure helpers for reviewing messy JSON payloads offline: key normalising,
# duplicate detection, type coercion and structural diffing. None of this
# runs on the graded path; inputs are never mutated.

def normalise_key(key):
    """Trim, lower-case and collapse inner whitespace of a mapping key."""
    return " ".join(str(key).strip().lower().split())


def strip_strings(value):
    """Recursively strip strings inside dicts/lists, copying containers."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return {k: strip_strings(v) for k, v in value.items()}
    if isinstance(value, list):
        return [strip_strings(v) for v in value]
    return value


def drop_empty(value):
    """Recursively drop None / empty-string / empty-container entries."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            cleaned = drop_empty(v)
            if cleaned is None or cleaned == "" or cleaned == [] or cleaned == {}:
                continue
            out[k] = cleaned
        return out
    if isinstance(value, list):
        return [
            cleaned for cleaned in (drop_empty(v) for v in value)
            if cleaned is not None and cleaned != "" and cleaned != []
        ]
    return value


def coerce_number(value):
    """Best-effort numeric coercion; returns the input when it fails."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip().replace(",", "")
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return value


def coerce_bool(value):
    """Map common truthy/falsy spellings to bool, else return input."""
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "yes", "y", "1", "on"):
        return True
    if text in ("false", "no", "n", "0", "off"):
        return False
    return value


def flatten(value, prefix="", sep="."):
    """Flatten nested dicts into dotted keys; lists keep their index."""
    out = {}
    if isinstance(value, dict):
        for k, v in value.items():
            key = prefix + sep + str(k) if prefix else str(k)
            out.update(flatten(v, key, sep))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            key = prefix + sep + str(i) if prefix else str(i)
            out.update(flatten(v, key, sep))
    else:
        out[prefix] = value
    return out


def key_paths(value, prefix=""):
    """All dotted key paths present in a nested structure, sorted."""
    return sorted(flatten(value, prefix).keys())


def find_duplicates(items):
    """Values occurring more than once, in first-repeat order."""
    seen = set()
    dupes = []
    for item in items:
        marker = repr(item)
        if marker in seen and item not in dupes:
            dupes.append(item)
        seen.add(marker)
    return dupes


def dedupe_records(records, key):
    """Keep the first record per key value, preserving order."""
    seen = set()
    out = []
    for record in records:
        marker = repr(record.get(key)) if isinstance(record, dict) else repr(record)
        if marker in seen:
            continue
        seen.add(marker)
        out.append(record)
    return out


def diff_keys(before, after):
    """Added / removed / changed dotted keys between two structures."""
    flat_before = flatten(before)
    flat_after = flatten(after)
    added = sorted(set(flat_after) - set(flat_before))
    removed = sorted(set(flat_before) - set(flat_after))
    changed = sorted(
        k for k in set(flat_before) & set(flat_after)
        if flat_before[k] != flat_after[k]
    )
    return {"added": added, "removed": removed, "changed": changed}


def type_histogram(value):
    """Count JSON value types across a whole nested structure."""
    counts = {}

    def walk(node):
        if isinstance(node, dict):
            counts["object"] = counts.get("object", 0) + 1
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            counts["array"] = counts.get("array", 0) + 1
            for v in node:
                walk(v)
        elif isinstance(node, bool):
            counts["boolean"] = counts.get("boolean", 0) + 1
        elif node is None:
            counts["null"] = counts.get("null", 0) + 1
        elif isinstance(node, (int, float)):
            counts["number"] = counts.get("number", 0) + 1
        else:
            counts["string"] = counts.get("string", 0) + 1

    walk(value)
    return counts


def max_depth(value):
    """Nesting depth of dicts/lists; scalars have depth 0."""
    if isinstance(value, dict):
        return 1 + max([max_depth(v) for v in value.values()] or [0])
    if isinstance(value, list):
        return 1 + max([max_depth(v) for v in value] or [0])
    return 0


def rename_keys(value, mapping):
    """Recursively rename dict keys through mapping, copying containers."""
    if isinstance(value, dict):
        return {
            mapping.get(k, k): rename_keys(v, mapping)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [rename_keys(v, mapping) for v in value]
    return value


def pick_fields(record, fields, default=None):
    """Project a record onto fields, filling missing ones with default."""
    return {f: record.get(f, default) for f in fields}


def cleanup_report(before, after):
    """One-glance summary of what a cleanup pass changed."""
    diff = diff_keys(before, after)
    return {
        "added": len(diff["added"]),
        "removed": len(diff["removed"]),
        "changed": len(diff["changed"]),
        "depth_before": max_depth(before),
        "depth_after": max_depth(after),
        "types_after": type_histogram(after),
    }

if __name__ == "__main__":
    raise SystemExit(main())
