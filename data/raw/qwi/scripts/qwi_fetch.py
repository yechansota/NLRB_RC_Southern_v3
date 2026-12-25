"""Fetch QWI R-latest county/state sector private files, verify md5 (uncompressed, per release md5sum),
keep sex=0 & agegrp=A00 rows, year>=2013. Usage: python -I qwi_fetch.py OUTDIR"""
import sys, os, gzip, hashlib, csv, io, urllib.request, datetime, time
out = sys.argv[1]; base = "https://lehd.ces.census.gov/data/qwi/R2026Q4/"
log = open(os.path.join(out, "fetch_log.csv"), "a")
for st in ["al","ga","nc","sc","tn"]:
    md5s = dict(l.split()[::-1] for l in urllib.request.urlopen(base+f"{st}/qwi_{st}.md5sum").read().decode().splitlines() if l.strip())
    ver = urllib.request.urlopen(base+f"{st}/version_qwi.txt").read().decode()
    open(os.path.join(out, f"version_qwi_{st}.txt"),"w").write(ver)
    for g in ["gc","gs"]:
        fn = f"qwi_{st}_sa_f_{g}_ns_op_u.csv.gz"; p = os.path.join(out, fn)
        for a in range(5):
            try:
                urllib.request.urlretrieve(base+f"{st}/{fn}", p); break
            except Exception as e:
                print("retry", fn, e, flush=True); time.sleep(10*(a+1))
        ts = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")+"Z"
        sha_gz = hashlib.sha256(open(p,"rb").read()).hexdigest()
        md5 = hashlib.md5(); n_all = n_keep = 0
        fo = open(os.path.join(out, fn.replace(".csv.gz","_tot.csv")), "w", newline="")
        with gzip.open(p, "rb") as f:
            hdr = f.readline(); md5.update(hdr); fo.write(hdr.decode())
            cols = hdr.decode().strip().split(","); i_sex, i_age, i_y = cols.index("sex"), cols.index("agegrp"), cols.index("year")
            for line in f:
                md5.update(line); n_all += 1
                r = line.decode().split(",", i_y+1)
                if r[i_sex]=="0" and r[i_age]=="A00" and int(r[i_y])>=2013:
                    fo.write(line.decode()); n_keep += 1
        fo.close()
        ok = md5.hexdigest()==md5s.get(fn[:-3])
        log.write(f"{fn},{ts},{sha_gz},{md5.hexdigest()},{ok},{n_all},{n_keep}\n"); log.flush()
        print(fn, ok, n_all, n_keep, flush=True)
