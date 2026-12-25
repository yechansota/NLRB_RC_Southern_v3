import os, sys, json, time, urllib.request, urllib.parse, hashlib, datetime
KEY = os.environ["DOL_KEY"]
BASE = "https://apiprod.dol.gov/v4/get/OSHA/{ds}/json"
def get(ds, filt, offset, limit=10000, sort_by="activity_nr"):
    q = {"limit": limit, "offset": offset, "sort": "asc", "sort_by": sort_by,
         "filter_object": json.dumps(filt), "X-API-KEY": KEY}
    url = BASE.format(ds=ds) + "?" + urllib.parse.urlencode(q)
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}), timeout=180) as r:
                return json.loads(r.read())
        except Exception as e:
            print("retry", a, type(e).__name__, str(e)[:120], file=sys.stderr); time.sleep(5 * (a + 1))
    raise SystemExit("failed")
def pull(ds, filt, out, limit=2000):
    rows, off = [], 0
    while True:
        d = get(ds, filt, off, limit)
        recs = d.get("data", d) if isinstance(d, dict) else d
        rows += recs
        print(ds, out, "offset", off, "got", len(recs), file=sys.stderr)
        if len(recs) < limit: break
        off += limit
    with open(out, "w") as f: json.dump(rows, f)
    return len(rows)
if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "test":
        d = get("inspection", {"and": [{"field": "site_state", "operator": "eq", "value": "GA"},
                                       {"field": "open_date", "operator": "gt", "value": "2013-01-01"}]}, 0, limit=2)
        print(type(d).__name__, list(d.keys()) if isinstance(d, dict) else len(d))
        recs = d.get("data", d) if isinstance(d, dict) else d
        print("n", len(recs), "keys", sorted(recs[0].keys()) if recs else None)
    elif mode == "inspection":
        if len(sys.argv) != 4: raise SystemExit("usage: dol_pull.py inspection ST OUT_DIR")
        st, out_dir = sys.argv[2], sys.argv[3]
        filt = {"and": [{"field": "site_state", "operator": "eq", "value": st},
                        {"field": "open_date", "operator": "gt", "value": "2012-12-31"},
                        {"field": "open_date", "operator": "lt", "value": "2026-01-01"}]}
        n = pull("inspection", filt, os.path.join(out_dir, f"inspection_{st}.json"))
        print(st, n)

def pull_related(ids_file, out, chunk=400):
    ids = json.load(open(ids_file))
    rows = []
    for i in range(0, len(ids), chunk):
        part = ids[i:i+chunk]
        d = get("related_activity", {"field": "activity_nr", "operator": "in", "value": part}, 0, limit=5000)
        recs = d.get("data", d) if isinstance(d, dict) else d
        if len(recs) >= 5000: raise SystemExit("chunk hit limit; reduce chunk")
        rows += recs
        if (i // chunk) % 25 == 0: print("related", i, len(rows), file=sys.stderr)
        time.sleep(0.5)
    json.dump(rows, open(out, "w"))
    print("related total", len(rows))
if __name__ == "__main__" and sys.argv[1] == "related":
    pull_related(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 400)
