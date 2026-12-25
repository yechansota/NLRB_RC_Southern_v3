"""Merge SC 2022-on table rows and text rows (multiset union on file, county, notice_date, impacted, type)."""
import pandas as pd,sys
d=sys.argv[1]
t=pd.read_csv(f"{d}/sc_raw_rows.csv"); t=t[(t.file_year>=2022)&(t.ncell==7)].copy()
p=t.cells.str.split("|",expand=True)
t=pd.DataFrame(dict(file=t.file,company=p[0],county=p[1],notice_date=p[2],event_date=p[3],impacted=pd.to_numeric(p[4].str.replace(",","")),type=p[5].str.replace(r"\s+"," ",regex=True),address=p[6],src="table"))
x=pd.read_csv(f"{d}/sc_2022on_parsed.csv"); x["type"]=x.type.str.replace(r"\s+"," ",regex=True)
x=x.rename(columns={"company_fragment":"company"}).assign(src="text",address=None)
k=["file","county","notice_date","impacted","type"]
t["i"]=t.groupby(k).cumcount(); x["i"]=x.groupby(k).cumcount()
m=t.merge(x[k+["i"]],on=k+["i"],how="outer",indicator=True)
add=x.merge(m[m._merge=="right_only"][k+["i"]],on=k+["i"])
out=pd.concat([t,add]).drop(columns="i")
rng=x.groupby("file")[["report_start","report_end"]].first()
out=out.drop(columns=[c for c in ["report_start","report_end"] if c in out]).join(rng,on="file")
out.to_csv(f"{d}/sc_2022on_rows.csv",index=False); print(out.groupby("file").agg(n=("impacted","size"),s=("impacted","sum"),text_only=("src",lambda z:(z=="text").sum())))
