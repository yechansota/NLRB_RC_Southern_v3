"""SC WARN reports 2022 on: text-line parse keyed on the 46 SC county names; reconciled to 'Total WARN' header."""
import pdfplumber,re,glob,os,sys,csv,pandas as pd
d,geo=sys.argv[1],sys.argv[2]
names=[r["label"].split(",")[0].replace(" County","") for r in csv.DictReader(open(geo)) if r["geo_level"]=="C"]
cty="|".join(sorted(map(re.escape,names+["Statewide - Multiple Counties"]),key=len,reverse=True))
pat=re.compile(rf"(?P<pre>.*?)\b(?P<county>{cty})\s+(?P<nd>\d{{1,2}}/\d{{1,2}}/\d{{4}})\s+(?P<ed>.+?)\s+(?P<n>[\d,]+)\s+(?P<type>(?:Permanent|Temporary)\s+(?:Layoff|Closure))\b(?P<post>.*)$")
out=[];chk=[]
for f in sorted(glob.glob(f"{d}/20*_South_Carolina_WARN_Report_*.pdf")):
    fn=os.path.basename(f); t="\n".join(pg.extract_text() or "" for pg in pdfplumber.open(f).pages)
    m=re.search(r"Total WARN:\s*(\d+)(?:\s+([\d,]+))?",t); hdr_n=int(m[1]); hdr_sum=int(m[2].replace(",","")) if m and m[2] else None
    sm=re.search(r"\nTotal\s+([\d,]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",t)
    rng=re.search(r"Start Date:\s*(\S+)\s*\nEnd Date:\s*(\S+)",t)
    rows=[]
    for ln in t.split("\n"):
        mm=pat.match(ln)
        if mm: rows.append(dict(file=fn,report_start=rng[1],report_end=rng[2],county=mm["county"],notice_date=mm["nd"],event_date=mm["ed"],impacted=int(mm["n"].replace(",","")),type=mm["type"],company_fragment=mm["pre"].strip()))
    out+=rows; s=sum(r["impacted"] for r in rows)
    chk.append(dict(file=fn,parsed_n=len(rows),header_n=hdr_n,parsed_sum=s,header_sum=hdr_sum,
        county_summary_sum=int(sm[1].replace(",","")) if sm else None,county_summary_n=sum(int(x) for x in sm.groups()[1:]) if sm else None))
pd.DataFrame(out).to_csv(f"{d}/sc_2022on_parsed.csv",index=False)
c=pd.DataFrame(chk); c.to_csv(f"{d}/sc_2022on_reconciliation.csv",index=False); print(c.to_string())
