"""Parse TCSG WARN entry pages. Keeps only non-personal fields (no contact names, phones, emails)."""
import re,html,json,glob,sys,os,pandas as pd
d=sys.argv[1]
KEEP={"GA WARN ID","Company Name","Zip Code","County","Type of Layoff or Closure","Trade Affected Layoff or Closure",
      "Number of Expected Dates Associated with WARN Event","NAICS","Event Type","County (if not in Georgia)","Number of Locations Associated with WARN Event","Total Employees at Worksite","WARN Notice Selection"}
cl=lambda x: re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",x))).strip()
j=json.load(open(f"{d}/ga_ajax.json")); lst={}
for r in j["data"]:
    c=[r[str(i)] for i in range(5)] if isinstance(r,dict) else r
    eid=re.search(r"entry/(\d+)/",c[0]).group(1); lst[eid]=dict(entry=eid,warn_id=cl(c[0]),submitted=c[2],total_affected=c[3])
recs=[];labels=set()
for p in glob.glob(f"{d}/entries/*.html"):
    eid=os.path.basename(p)[:-5]; s=open(p,encoding="utf-8").read()
    rows=re.findall(r"<tr[^>]*>\s*<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>",s,re.S)
    f={}
    for k,v in rows:
        k=cl(k); labels.add(k)
        if k in KEEP or re.search(r"date of separation|number of (affected )?employees|union|represented|affected",k,re.I): f[k]=cl(v)
    recs.append({**lst.get(eid,{"entry":eid}),**f})
df=pd.DataFrame(recs); df.to_csv(f"{d}/ga_parsed.csv",index=False)
print(len(df)); print(sorted(labels))
