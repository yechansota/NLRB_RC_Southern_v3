"""ZIP -> 2020 ZCTA coverage of private OSHA inspections. Usage: zcta_check.py [RAW_DIR] (default: this repo's data/raw)."""
import json, os, sys
import pandas as pd
RAW=sys.argv[1] if len(sys.argv)>1 else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
z=pd.read_csv(f"{RAW}/geo/tab20_zcta520_county20_natl.txt",sep="|",dtype=str,encoding="utf-8-sig")
z=z[z.GEOID_ZCTA5_20.notna()&(z.GEOID_ZCTA5_20!="")]
z["land"]=z.AREALAND_PART.astype(float)
g=z.groupby("GEOID_ZCTA5_20")
tot=g.land.transform("sum"); z["share"]=z.land/tot.where(tot>0)
dom=z.sort_values("share",ascending=False).drop_duplicates("GEOID_ZCTA5_20").set_index("GEOID_ZCTA5_20")
ncty=g.GEOID_COUNTY_20.nunique()
fips={"AL":"01","GA":"13","NC":"37","SC":"45","TN":"47"}
rows=[]
for st,f in fips.items():
    d=pd.DataFrame(json.load(open(f"{RAW}/osha/inspection_{st}.json")))
    d=d[d.owner_type=="A"]
    zp=d.site_zip.astype(str).str.strip().str[:5]
    valid=zp.str.fullmatch(r"\d{5}")
    m=zp[valid].map(dom.share); c=zp[valid].map(dom.GEOID_COUNTY_20); n=zp[valid].map(ncty)
    cpl=d[valid&(d.insp_type=="B")]
    rows.append(dict(state=st,private_insp=len(d),zip_invalid=round(1-valid.mean(),4),
        no_zcta=round(m.isna().mean(),4), multi_county=round((n>1).mean(),4),
        dominant_lt_90pct=round((m<0.9).mean(),4), county_other_state=round((c.str[:2]!=f)[c.notna()].mean(),4),
        complaint_no_zcta=round(cpl.site_zip.astype(str).str[:5].map(dom.share).isna().mean(),4)))
print(pd.DataFrame(rows).to_string(index=False))
