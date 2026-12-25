"""Compare geocoded counties with ZCTA counties. Reads every part_0X.csv and out_part_0X.csv in data/raw/geo/geocode.
Usage: geocode_eval.py [OUT_DIR] (where geocode_eval.csv is written; default: the same folder)."""
import csv, glob, os, sys
import pandas as pd
RAW=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
OUT=sys.argv[1] if len(sys.argv)>1 else f"{RAW}/geo/geocode"
IN=f"{RAW}/geo/geocode"
parts=sorted(glob.glob(f"{IN}/part_*.csv")); outs=sorted(glob.glob(f"{IN}/out_part_*.csv"))
if not parts or [os.path.basename(f) for f in outs]!=["out_"+os.path.basename(f) for f in parts]: raise SystemExit(f"input and output parts do not pair up: {parts} {outs}")
rows=[]
for f in outs:
    for r in csv.reader(open(f,encoding="utf-8",errors="replace")): rows.append(r+[""]*(12-len(r)))
g=pd.DataFrame([r[:12] for r in rows],columns=["uid","input","match","mtype","matched","xy","tlid","side","st","cty","tract","block"])
g["uid"]=g.uid.astype(int); g["county_geo"]=g.st+g.cty
u=pd.concat([pd.read_csv(f,header=None,names=["uid","addr","city","state","zip5"],dtype={"zip5":str}) for f in parts],ignore_index=True)
if u.uid.duplicated().any() or g.uid.duplicated().any() or set(u.uid)!=set(g.uid): raise SystemExit("address ids differ between part_* and out_part_*")
z=pd.read_csv(f"{RAW}/geo/tab20_zcta520_county20_natl.txt",sep="|",dtype=str,encoding="utf-8-sig"); z=z[z.GEOID_ZCTA5_20.fillna("")!=""]
z["land"]=z.AREALAND_PART.astype(float); z["sh"]=z.land/z.groupby("GEOID_ZCTA5_20").land.transform("sum")
dom=z.sort_values("sh",ascending=False).drop_duplicates("GEOID_ZCTA5_20").set_index("GEOID_ZCTA5_20")
cand=z.groupby("GEOID_ZCTA5_20").GEOID_COUNTY_20.apply(set)
u=u.merge(g[["uid","match","mtype","county_geo"]],on="uid",how="left")
u["dom_area"]=u.zip5.map(dom.GEOID_COUNTY_20); u["dom_sh"]=u.zip5.map(dom.sh)
u["in_cand"]=[ (c in s) if isinstance(s,set) and c else None for c,s in zip(u.county_geo,u.zip5.map(cand))]
a=pd.read_csv(f"{IN}/activity_uid.csv"); w=a.uid.value_counts(); u["n_insp"]=u.uid.map(w)
m=u[u.match=="Match"]
def summ(x):
    mm=x[x.match=="Match"]
    return pd.Series({"addresses":len(x),"insp":x.n_insp.sum(),"match_rate_insp":round(x[x.match=="Match"].n_insp.sum()/x.n_insp.sum(),3),
      "exact_share":round((mm.mtype=="Exact").mean(),3),"geo_in_zcta_counties":round(mm.in_cand.mean(),3),
      "agree_area_dominant_insp":round((mm.county_geo==mm.dom_area).mul(mm.n_insp).sum()/mm.n_insp.sum(),3)})
print(u.groupby("state").apply(summ).to_string()); print(summ(u).to_string())
print("match types",u.match.value_counts().to_dict())
u.to_csv(f"{OUT}/geocode_eval.csv",index=False)
