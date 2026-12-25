"""Assign each private complaint inspection the HUD county with the largest bus_ratio (ties: lowest geoid).
Usage: hud_assign_eval.py [HUD_DIR] [OSHA_DIR] [GEO_DIR] [OUT_CSV]; defaults are this repo's data/raw folders.
Per-ZIP files are read from HUD_DIR/zip and zip_single if extracted, otherwise from the tarball in HUD_DIR."""
import glob,json,os,sys,tarfile
import pandas as pd
RAW=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
d0=sys.argv[1] if len(sys.argv)>1 else f"{RAW}/hud"
osha=sys.argv[2] if len(sys.argv)>2 else f"{RAW}/osha"
geo=sys.argv[3] if len(sys.argv)>3 else f"{RAW}/geo"
out=sys.argv[4] if len(sys.argv)>4 else f"{d0}/osha_complaint_county_hud.csv"
def per_zip(sub):
    """{zip_year file stem: parsed JSON}; a 404 is stored as a list holding an error message."""
    if os.path.isdir(f"{d0}/{sub}"): return {os.path.basename(f)[:-5]:json.load(open(f)) for f in glob.glob(f"{d0}/{sub}/*.json")}
    with tarfile.open(f"{d0}/hud_zip_county_per_zip_pre2021.tar.gz") as t:
        return {os.path.basename(m.name)[:-5]:json.load(t.extractfile(m)) for m in t if m.isfile() and m.name.startswith(sub+"/")}
def load(j):
    if not isinstance(j,dict): return None
    r=pd.DataFrame(j["data"]["results"]); r["zip"]=r["zip"].astype(str).str.zfill(5) if "zip" in r else j["data"]["input"]; r["y"]=int(j["data"]["year"]); return r
st=pd.concat([load(json.load(open(f))) for f in glob.glob(f"{d0}/hud_zip_county_*q4.json")])
multi=per_zip("zip"); zp=pd.concat([x for x in map(load,multi.values()) if x is not None])
def pick(r):
    r=r.copy(); r["w"]=r.bus_ratio.where(r.groupby(["zip","y"]).bus_ratio.transform("sum")>0, r.tot_ratio)
    r["fallback_tot"]=r.groupby(["zip","y"]).bus_ratio.transform("sum")<=0
    r=r.sort_values(["zip","y","w","geoid"],ascending=[True,True,False,True])
    r["tied_top"]=(r.w==r.groupby(["zip","y"]).w.transform("max")).groupby([r.zip,r.y]).transform("sum")>1
    top=r.drop_duplicates(["zip","y"])[["zip","y","geoid","w","fallback_tot","tied_top"]].rename(columns={"geoid":"county_hud","w":"hud_ratio"})
    n=r[r.w>0].groupby(["zip","y"]).size().rename("hud_n_counties")
    return top.join(n,on=["zip","y"])
A=pick(st); B=pick(zp)
# single-county sample check
s=pd.concat([x for x in map(load,per_zip("zip_single").values()) if x is not None]); S=pick(s)
ref=A[A.y==2021].set_index("zip")
S["c2021"]=S.zip.map(ref.county_hud)
print("single-ZIP sample: n",len(S),"multi-county in that year",(S.hud_n_counties>1).sum(),"county differs from 2021",(S.county_hud!=S.c2021).sum(),"min ratio",S.hud_ratio.min().round(3))
rows=[]
for stt in ["AL","GA","NC","SC","TN"]:
    d=pd.DataFrame(json.load(open(f"{osha}/inspection_{stt}.json"))); d=d[(d.owner_type=="A")&(d.insp_type=="B")]
    d["zip"]=d.site_zip.astype(str).str[:5]; d["y"]=d.open_date.str[:4].astype(int); d["st"]=stt; rows.append(d[["activity_nr","zip","y","st"]])
X=pd.concat(rows)
a=X[X.y>=2021].merge(A,on=["zip","y"],how="left")
b=X[X.y<=2020].merge(B,on=["zip","y"],how="left")
b2=b[b.county_hud.isna()].drop(columns=["county_hud","hud_ratio","fallback_tot","tied_top","hud_n_counties"]).assign(y2=2021).merge(A.rename(columns={"y":"y2"}),on=["zip","y2"],how="left").drop(columns="y2")
b=pd.concat([b[b.county_hud.notna()].assign(vintage="per_zip_year"),b2.assign(vintage="2021q4")])
a["vintage"]="state_year"
Y=pd.concat([a,b])
# pre-2021 ZIP-years that fell back to the 2021q4 state file
req=pd.read_csv(f"{d0}/zipyears_pre2021_complaints.csv",dtype=str); req=set(req.zip+"_"+req.year+"q4")
miss=req-set(multi); e404={k for k in req&set(multi) if not isinstance(multi[k],dict)}
b2=b2.assign(key=b2.zip+"_"+b2.y.astype(str)+"q4")
f4=b2[b2.key.isin(e404)]; fm=b2[b2.hud_n_counties>1]
print(f"multi-county ZIP-years requested {len(req)}: 404 {len(e404)}, not pulled {len(miss)}; fell back to 2021q4 after a 404: {f4.key.nunique()} ZIP-years, {len(f4)} complaints")
print(f"all pre-2021 fallbacks to 2021q4: {b2.key.nunique()} ZIP-years, {len(b2)} complaints; multi-county in 2021q4: {fm.key.nunique()} ZIP-years, {len(fm)} complaints; no county in 2021q4: {b2[b2.county_hud.isna()].key.nunique()} ZIP-years, {int(b2.county_hud.isna().sum())} complaints")
tie=Y[Y.tied_top.eq(True)]
print(f"ties for the largest ratio (lowest geoid taken): {tie.drop_duplicates(['zip','y']).shape[0]} ZIP-years, {len(tie)} complaints")
Y=Y.drop(columns="tied_top")
Y["state_ok"]=Y.county_hud.str[:2].map({"01":"AL","13":"GA","37":"NC","45":"SC","47":"TN"})==Y.st
print(Y.groupby("st").apply(lambda g:pd.Series({"complaints":len(g),"no_hud":round(g.county_hud.isna().mean(),4),"county_other_state":round((~g.state_ok&g.county_hud.notna()).mean(),4),
   "ratio_lt_0.9":round((g.hud_ratio<0.9).mean(),4),"fallback_tot":round(g.fallback_tot.fillna(False).mean(),4)})).to_string())
G=pd.read_csv(f"{geo}/geocode/geocode_eval.csv",dtype={"county_geo":str,"dom_area":str,"zip5":str})
lk=pd.read_csv(f"{geo}/geocode/activity_uid.csv")
g=lk.merge(G[["uid","match","county_geo","dom_area","state"]],on="uid").merge(Y[["activity_nr","county_hud","hud_ratio"]],on="activity_nr",how="left")
m=g[g.match=="Match"]
print("vs geocode (matched multi-county-ZIP complaints): n",len(m),"HUD agree",round((m.county_hud==m.county_geo).mean(),4),"area agree",round((m.dom_area==m.county_geo).mean(),4))
print(m.groupby("state").apply(lambda x:pd.Series({"n":len(x),"hud_agree":round((x.county_hud==x.county_geo).mean(),3),"area_agree":round((x.dom_area==x.county_geo).mean(),3)})).to_string())
for t in [0.5,0.7,0.9]:
    k=m[m.hud_ratio>=t]; print(f"hud_ratio>={t}: share {len(k)/len(m):.3f} agree {(k.county_hud==k.county_geo).mean():.3f}")
Y.to_csv(out,index=False)
