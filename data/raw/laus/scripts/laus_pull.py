"""Pull BLS LAUS county and state series (not seasonally adjusted) via API v2. Key from env BLS_API_KEY.
Usage: python -I laus_pull.py <fips_list.txt> <start_year> <end_year> <out.json>"""
import json, os, sys, time, urllib.request
KEY = os.environ["BLS_API_KEY"]
fips = [l.strip() for l in open(sys.argv[1]) if l.strip()]
y0, y1, out = sys.argv[2], sys.argv[3], sys.argv[4]
ids = []
for f in fips:
    for m in ("03", "04", "05", "06"):
        ids.append(f"LAUST{f[:2]}00000000000{m}" if f.endswith("000") else f"LAUCN{f}00000000{m}")
res = {}
for i in range(0, len(ids), 50):
    body = json.dumps({"seriesid": ids[i:i+50], "startyear": y0, "endyear": y1, "registrationkey": KEY}).encode()
    for a in range(4):
        try:
            req = urllib.request.Request("https://api.bls.gov/publicAPI/v2/timeseries/data/", data=body,
                                         headers={"Content-Type": "application/json", "User-Agent": "research-client"})
            d = json.loads(urllib.request.urlopen(req, timeout=120).read())
            if d["status"] != "REQUEST_SUCCEEDED": raise RuntimeError(d["message"])
            break
        except Exception as e:
            print("retry", a, str(e)[:150], file=sys.stderr); time.sleep(10 * (a + 1))
    else:
        raise SystemExit("failed at batch %d" % i)
    for s in d["Results"]["series"]: res[s["seriesID"]] = s["data"]
    if d.get("message"): print("msg", d["message"][:3], file=sys.stderr)
    time.sleep(1)
json.dump(res, open(out, "w"))
print("series", len(res), "of", len(ids))
