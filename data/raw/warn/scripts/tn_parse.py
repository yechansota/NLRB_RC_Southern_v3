import re,html,sys,pandas as pd
d=sys.argv[1]; s=open(f"{d}/rep.html",encoding="utf-8").read()
cl=lambda x: re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",x))).strip()
recs=[]
for t in re.findall(r"<table.*?</table>",s,re.S):
    for r in re.findall(r"<tr.*?</tr>",t,re.S):
        c=[cl(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>",r,re.S)]
        if c and c[0]!="Date of Posting" and len(c)>=6: recs.append(dict(src="table",posted=c[0],company=c[1],county=c[2],affected=c[3],event_date=c[4],notice=c[5]))
for p in re.findall(r"<p>(<strong>Date Notice Posted:.*?)</p>",s,re.S):
    f=dict((cl(k).strip("| ").rstrip(":").strip(),cl(v).strip("| ").strip()) for k,v in re.findall(r"<strong>(.*?)</strong>(.*?)(?=<strong>|$)",p,re.S))
    recs.append(dict(src="p",posted=f.get("Date Notice Posted"),company=f.get("Company"),county=f.get("County"),affected=f.get("Affected Workers"),event_date=f.get("Closure/Layoff Date"),notice=f.get("Notice/Type")))
df=pd.DataFrame(recs); df.to_csv(f"{d}/tn_parsed.csv",index=False)
df["pd"]=pd.to_datetime(df.posted,errors="coerce",format="mixed")
df["nyr"]=df.notice.str.extract(r"#?(20\d\d)\d{5}")
df["aff"]=pd.to_numeric(df.affected.str.replace(",",""),errors="coerce")
print(len(df), df.src.value_counts().to_dict(), "bad posted",df.pd.isna().sum(),"bad affected",df.aff.isna().sum(),"no notice nr",df.nyr.isna().sum())
print(pd.crosstab(df.pd.dt.year,df.nyr))
print("dup notice nr:",df.notice.duplicated().sum(), "dup full row:",df.duplicated(["posted","company","county","affected","notice"]).sum())
print(df[df.aff.isna()|df.nyr.isna()][["posted","company","county","affected","notice"]].to_string()[:3000])
