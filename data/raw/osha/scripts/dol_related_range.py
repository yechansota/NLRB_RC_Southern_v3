import os, sys, json, time, urllib.request, urllib.parse
KEY = os.environ["DOL_KEY"]; lo, hi = int(sys.argv[1]), int(sys.argv[2]); OUT = sys.argv[3]
state = OUT + ".state"
start = json.load(open(state))["next"] if os.path.exists(state) else lo
f_out = open(OUT, "a")
while True:
    flt = {"and": [{"field": "activity_nr", "operator": "gt", "value": start - 1}, {"field": "activity_nr", "operator": "lt", "value": hi + 1}]}
    q = urllib.parse.urlencode({"limit": 10000, "offset": 0, "sort": "asc", "sort_by": "activity_nr", "filter_object": json.dumps(flt), "X-API-KEY": KEY})
    for a in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://apiprod.dol.gov/v4/get/OSHA/related_activity/json?" + q, headers={"User-Agent": "research-client"}), timeout=180) as r:
                recs = json.loads(r.read())["data"]; break
        except Exception as e:
            print("retry", a, e, file=sys.stderr, flush=True); time.sleep(min(120, 5 * 2 ** a))
    else:
        raise SystemExit("failed at %d" % start)
    for x in recs: f_out.write(json.dumps(x) + "\n")
    f_out.flush()
    print("start", start, "got", len(recs), file=sys.stderr, flush=True)
    if len(recs) < 10000: break
    last = recs[-1]["activity_nr"]
    if last == start: raise SystemExit("single activity_nr exceeds page")
    start = last  # inclusive restart; duplicates removed later
    json.dump({"next": start}, open(state, "w"))
print("done")
