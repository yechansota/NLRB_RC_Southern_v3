"""Download BLS QCEW open-data CSV slices (industry 10 = total, all industries) and keep the five study states.

Usage: python -I qcew_fetch.py <first_year> <last_year> <raw_dir> <out_csv>
Slices: https://data.bls.gov/cew/data/api/{year}/{qtr}/industry/10.csv (BLS serves 2014 onward).
Each downloaded slice is kept in <raw_dir> and listed with its SHA-256 in <raw_dir>/SHA256SUMS.
The output keeps own_code 0 and 5, agglvl_code 50, 51, 70, 71, state FIPS 01, 13, 37, 45, 47, all columns as published.
"""
import csv, hashlib, os, sys, time, urllib.request

STATES = {"01", "13", "37", "45", "47"}
KEEP_OWN, KEEP_AGG = {"0", "5"}, {"50", "51", "70", "71"}

def main(y0, y1, raw_dir, out_csv):
    os.makedirs(raw_dir, exist_ok=True)
    sums, header, kept = [], None, []
    for y in range(y0, y1 + 1):
        for q in (1, 2, 3, 4):
            p = os.path.join(raw_dir, f"i10_{y}_{q}.csv")
            if not os.path.exists(p):
                url = f"https://data.bls.gov/cew/data/api/{y}/{q}/industry/10.csv"
                req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
                with urllib.request.urlopen(req, timeout=180) as r, open(p, "wb") as f:
                    f.write(r.read())
                time.sleep(2)
            sums.append(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.basename(p)}")
            with open(p, newline="") as f:
                rd = csv.DictReader(f)
                header = header or rd.fieldnames
                kept += [r for r in rd if r["area_fips"][:2] in STATES and r["own_code"] in KEEP_OWN and r["agglvl_code"] in KEEP_AGG]
    open(os.path.join(raw_dir, "SHA256SUMS"), "w").write("\n".join(sums) + "\n")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header); w.writeheader(); w.writerows(kept)
    print(len(kept), "rows written")

if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4])
