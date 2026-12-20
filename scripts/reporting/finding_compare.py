#!/usr/bin/env python3
"""Compare lint findings with the last published report.

The PR's current-findings comment stores a snapshot of its published findings.
This module compares that snapshot with a new scan:

- Identity: severity, code, path, message, item kind, and item name
- Location: changing only the line number does not count as a new finding.
- Presentation: title and shared guidance changes do not count as new findings.
- Duplicates: two identical findings count twice; fixing one clears only one.
- Message changes: a changed message clears the old finding and adds a new one.

`merge_state` keeps unchanged findings linked to their first reported commit.
"""

import json
from collections import defaultdict, deque

# Lint-finding severities the report tracks. Change records
# (`severity: "success"`) and unknown severities never enter comparisons.
FINDING_SEVERITIES = ("error", "warning", "hint", "reminder", "ai_reminder")

# Location shifts and presentation changes are not new findings.
_IDENTITY_FIELDS = ("severity", "code", "path", "message", "item_kind", "item_name")


def load_records(path):
    """Records from a run's JSON document; `None` when unusable.

    A missing, unparseable or non-list document is a failed collection,
    never an empty successful result; callers must not publish state
    derived from `None`.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            records = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(records, list):
        return None
    return records


def findings(records):
    """The lint findings in a record list, input order preserved."""
    return [
        record
        for record in records
        if isinstance(record, dict) and record.get("severity") in FINDING_SEVERITIES
    ]


def identity(record):
    """Comparison identity of one finding record."""
    return tuple(str(record.get(field) or "") for field in _IDENTITY_FIELDS)


def entry(record, revision):
    """Stored snapshot entry: a finding plus the revision it describes."""
    return {"record": record, "revision": revision}


def merge_state(old_entries, records, revision):
    """Split findings into `(retained, added, cleared)`, preserving duplicate counts.

    Outputs:
    - `retained`: current records, with original line numbers and revisions
    - `added`: new records paired with `revision`
    - `cleared`: stored entries with no remaining match
    """
    old = defaultdict(deque)
    for stored in old_entries:
        old[identity(stored["record"])].append(stored)

    retained, added = [], []
    for record in records:
        matches = old.get(identity(record))
        if not matches:
            added.append(entry(record, revision))
            continue

        stored = matches.popleft()
        pinned = dict(record, line=stored["record"].get("line"))
        retained.append(entry(pinned, stored["revision"]))

    cleared = [stored for matches in old.values() for stored in matches]
    return retained, added, cleared
