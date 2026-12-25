import pdfplumber,glob,re,sys,os,pandas as pd
d=sys.argv[1]; out=[]; totals={}
for f in sorted(glob.glob(f"{d}/*.pdf")):
    fn=os.path.basename(f); fy=int(fn[:4])
    with pdfplumber.open(f) as p:
        rows=[]
        for pg in p.pages:
            for tb in pg.extract_tables(): rows+=tb
        txt="\n".join(pg.extract_text() or "" for pg in p.pages)
    m=re.search(r"\nTotal\s+([\d,]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",txt)
    totals[fn]=m.groups() if m else None
    hdr=None
    for r in rows:
        c=[(x or "").replace("\n"," ").strip() for x in r]
        j=" ".join(c)
        if ("Company" in c) : hdr=c; continue
        if hdr is None:
            if "Company" in j and ("Location" in j or "County" in j): hdr=c; continue
            if c and c[0].startswith("Company"): hdr=c; continue
        cc=[x for x in c if x!=""]
        if len(cc)<4 or cc[0] in("Company","Total") or "WARN Notification" in j: continue
        out.append(dict(file=fn,file_year=fy,cells="|".join(cc),ncell=len(cc)))
df=pd.DataFrame(out); df.to_csv(f"{d}/sc_raw_rows.csv",index=False)
print(df.groupby("file").agg(rows=("cells","size"),ncell_mode=("ncell",lambda x:x.mode()[0]),ncell_min=("ncell","min"),ncell_max=("ncell","max")))
for k,v in totals.items(): print(k,v)
