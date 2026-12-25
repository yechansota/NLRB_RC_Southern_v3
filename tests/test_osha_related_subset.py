"""The committed related_activity subset must equal the full extract restricted to the inspection files."""
import json
import os

import pytest

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
OSHA = os.path.join(RAW, "osha")
SUB = os.path.join(OSHA, "related_activity_inspections.jsonl")
FULL = os.path.join(OSHA, "related_activity_range.jsonl")


def _ids():
    ids = set()
    for st in ["AL", "GA", "NC", "SC", "TN"]:
        ids |= {r["activity_nr"] for r in json.load(open(os.path.join(OSHA, f"inspection_{st}.json")))}
    return ids


@pytest.mark.skipif(not os.path.exists(SUB), reason="subset not present")
def test_subset_keys_and_no_duplicates():
    rows = [line for line in open(SUB)]
    assert len(rows) == len(set(rows))
    ids = _ids()
    assert all(json.loads(r)["activity_nr"] in ids for r in rows)


@pytest.mark.skipif(not (os.path.exists(SUB) and os.path.exists(FULL)), reason="full extract not present (not in Git)")
def test_subset_equals_restricted_full():
    ids = _ids()
    full = {json.dumps(json.loads(l), sort_keys=True) for l in open(FULL) if json.loads(l)["activity_nr"] in ids}
    sub = {l.rstrip("\n") for l in open(SUB)}
    assert sub == full
