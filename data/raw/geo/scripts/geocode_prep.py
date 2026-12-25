"""Unique site addresses of private complaint inspections in multi-county ZCTAs, split into part_0X.csv for the Census
batch geocoder. Usage: geocode_prep.py [OUT_DIR] (default: this repo's data/raw/geo/geocode)."""
import csv, json, os, sys
import pandas as pd
PART=2000   # addresses per part
RAW=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
OUT=sys.argv[1] if len(sys.argv)>1 else f"{RAW}/geo/geocode"
os.makedirs(OUT,exist_ok=True)
z=pd.read_csv(f"{RAW}/geo/tab20_zcta520_county20_natl.txt",sep="|",dtype=str,encoding="utf-8-sig")
z=z[z.GEOID_ZCTA5_20.fillna("")!=""]; nc=z.groupby("GEOID_ZCTA5_20").GEOID_COUNTY_20.nunique()
out=[]
for st in ["AL","GA","NC","SC","TN"]:
    d=pd.DataFrame(json.load(open(f"{RAW}/osha/inspection_{st}.json")))
    d=d[(d.owner_type=="A")&(d.insp_type=="B")]
    d["zip5"]=d.site_zip.astype(str).str[:5]
    d["multi"]=d.zip5.map(nc).fillna(0)>1
    out.append(d[["activity_nr","site_address","site_city","site_state","zip5","multi"]])
a=pd.concat(out); print("private complaint inspections",len(a),"in multi-county ZCTA",a.multi.sum())
m=a[a.multi].copy()
m["key"]=(m.site_address.fillna("").str.upper().str.strip()+"|"+m.site_city.fillna("").str.upper().str.strip()+"|"+m.site_state+"|"+m.zip5)
u=m.drop_duplicates("key").reset_index(drop=True); u["uid"]=range(len(u))
print("unique addresses",len(u),"blank street",(u.site_address.fillna("").str.strip()=="").sum())
m.merge(u[["key","uid"]],on="key")[["activity_nr","uid"]].to_csv(f"{OUT}/activity_uid.csv",index=False)
for i in range(0,len(u),PART):
    u.iloc[i:i+PART][["uid","site_address","site_city","site_state","zip5"]].to_csv(f"{OUT}/part_{i//PART:02d}.csv",index=False,header=False,quoting=csv.QUOTE_MINIMAL)
