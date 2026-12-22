"""Read-only, three-way JSON comparison for collections of records with string IDs.

Run locally with Python 3.10+:
    python3 compare_snapshots.py base.json left.json right.json

Use a shared, unchanged base and two independent edits of that base.
Top-level arrays contain flat records. Each record requires a unique "id".
Array order is ignored. Nested field values are compared as a whole.
Other top-level keys (e.g. format) must be identical across the three files.
The report lists IDs and changed field names, never the field contents.
Keep inputs and reports private. There is no network or file write operation.

Exit 0: no overlapping edits detected. Cross-record dependencies still need review.
Exit 1: a conflict requires review. Exit 2: invalid input or read error.
"""
import argparse
import json
from pathlib import Path

ABSENT = object()


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate object key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("Invalid JSON number")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=reject_duplicates, parse_constant=reject_constant)


def index(records):
    entries = {}
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Expected objects in a collection")
        key = item.get("id")
        if not isinstance(key, str) or not key.strip() or key in entries:
            raise ValueError("Missing, invalid or duplicate ID")
        entries[key] = item
    return entries


def canonical(value):
    if value is ABSENT:
        return ABSENT
    return json.dumps(value, sort_keys=True, allow_nan=False)


def classify(base, left, right):
    base, left, right = map(canonical, (base, left, right))
    if left == right:
        return None if base == left else "both"
    if base == left:
        return "right"
    if base == right:
        return "left"
    return "conflict"


def compare(base, left, right):
    docs = (base, left, right)
    if not all(isinstance(d, dict) and d.keys() == base.keys() for d in docs):
        raise ValueError("Expected objects with identical top-level keys")
    changes = []
    for name in sorted(base):
        parts = [d[name] for d in docs]
        if not all(isinstance(p, list) for p in parts):
            if classify(*parts):
                raise ValueError("Mismatched metadata or collection type")
            continue
        tables = [index(p) for p in parts]
        for key in sorted(set().union(*tables)):
            rows = [table.get(key, ABSENT) for table in tables]
            # Adding the same ID twice or editing a deleted row needs row-level review.
            fields = [None] if ABSENT in rows else sorted(set().union(*rows))
            for field in fields:
                values = rows if field is None else [row.get(field, ABSENT) for row in rows]
                result = classify(*values)
                if result:
                    changes.append(dict(collection=name, id=key, field=field, result=result))
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("base", "left", "right"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        changes = compare(read(args.base), read(args.left), read(args.right))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(changes, indent=2))
    return int(any(c["result"] == "conflict" for c in changes))


if __name__ == "__main__":
    raise SystemExit(main())
