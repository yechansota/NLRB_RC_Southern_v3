"""Subset OSHA related_activity to the inspections in inspection_<ST>.json.

Keeps every related_activity row (all rel_type values) whose activity_nr is one of the
inspection files' activity_nr values, drops exact duplicate rows (created by the
inclusive restart of dol_related_range.py), and writes them sorted by
(activity_nr, rel_type, rel_act_nr, full row text), so the output is the same on every run.

usage: python -I related_subset.py <osha_dir> <out.jsonl>
"""
import json
import os
import sys

STATES = ["AL", "GA", "NC", "SC", "TN"]


def main(osha_dir, out):
    ids = set()
    for st in STATES:
        for r in json.load(open(os.path.join(osha_dir, f"inspection_{st}.json"))):
            ids.add(r["activity_nr"])
    seen, n_in = set(), 0
    with open(os.path.join(osha_dir, "related_activity_range.jsonl")) as f:
        for line in f:
            n_in += 1
            r = json.loads(line)
            if r["activity_nr"] in ids:
                seen.add(json.dumps(r, sort_keys=True))
    rows = sorted((json.loads(s) for s in seen),
                  key=lambda r: (r["activity_nr"], r["rel_type"] or "", r["rel_act_nr"] or 0, json.dumps(r, sort_keys=True)))
    with open(out, "w") as g:
        for r in rows:
            g.write(json.dumps(r, sort_keys=True) + "\n")
    print(f"inspections {len(ids)}; rows read {n_in}; rows kept {len(rows)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
